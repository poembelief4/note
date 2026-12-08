import argparse
import collections
import csv
import itertools
import json
import math
from pathlib import Path

import numpy as np
from scipy import linalg, optimize, special, stats

ROOT = Path(__file__).resolve().parents[1] / "data"
TYPES = (3, 4, 5)
PAIRS = ((4, 3), (5, 3), (5, 4))


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def estimate(count, total):
    if total <= 0:
        raise ValueError("An interval requires at least one image")
    rate = count / total
    z = stats.norm.ppf(0.975)
    denominator = 1 + z**2 / total
    center = (rate + z**2 / (2 * total)) / denominator
    half = z * math.sqrt((rate * (1 - rate) + z**2 / (4 * total)) / total) / denominator
    return {"n": total, "count": count, "rate": rate, "ci": [max(0.0, center - half), min(1.0, center + half)]}


def exact_3x2(table):
    ns = table.sum(axis=1).tolist()
    k = int(table[:, 1].sum())
    weights = [[special.gammaln(n + 1) - special.gammaln(i + 1) - special.gammaln(n - i + 1)
                for i in range(n + 1)] for n in ns]
    log_normalizer = special.gammaln(sum(ns) + 1) - special.gammaln(k + 1) - special.gammaln(sum(ns) - k + 1)
    observed = sum(w[int(row[1])] for w, row in zip(weights, table, strict=True))
    p = 0.0
    for m0 in range(max(0, k - ns[1] - ns[2]), min(ns[0], k) + 1):
        for m1 in range(max(0, k - m0 - ns[2]), min(ns[1], k - m0) + 1):
            log_prob = weights[0][m0] + weights[1][m1] + weights[2][k - m0 - m1]
            if log_prob <= observed + 1e-10:
                p += math.exp(log_prob - log_normalizer)
    return min(1.0, p)


class FirthModel:
    def __init__(self, x, y):
        self.x = np.asarray(x, dtype=float)
        self.y = np.asarray(y, dtype=float)
        self.p = self.x.shape[1]
        if np.linalg.matrix_rank(self.x) != self.p:
            raise ValueError("Design matrix is not full rank")

    def objective(self, beta):
        eta = self.x @ beta
        prob = special.expit(eta)
        weights = prob * special.expit(-eta)
        information = self.x.T @ (weights[:, None] * self.x)
        try:
            cholesky = linalg.cholesky(information, lower=True, check_finite=False)
        except linalg.LinAlgError:
            return np.inf, np.zeros_like(beta)
        # Firth's correction augments the score with h_i * (1/2 - p_i).
        standardized = linalg.solve_triangular(cholesky, self.x.T, lower=True, check_finite=False)
        leverage = weights * np.einsum("ij,ij->j", standardized, standardized)
        log_likelihood = np.sum(-np.logaddexp(0, np.where(self.y == 1, -eta, eta)))
        penalty = np.log(np.diag(cholesky)).sum()
        gradient = self.x.T @ (self.y - prob + leverage * (0.5 - prob))
        return -(log_likelihood + penalty), -gradient

    def fit(self, constraints=None, values=None, start=None):
        if constraints is None:
            offset = np.zeros(self.p)
            basis = np.eye(self.p)
        else:
            constraints = np.atleast_2d(constraints)
            values = np.atleast_1d(values)
            offset = np.linalg.lstsq(constraints, values, rcond=None)[0]
            basis = linalg.null_space(constraints)

        def restricted(theta):
            value, gradient = self.objective(offset + basis @ theta)
            return value, basis.T @ gradient

        theta0 = np.zeros(basis.shape[1]) if start is None else basis.T @ (start - offset)
        fit = optimize.minimize(restricted, theta0, method="BFGS", jac=True, options={"maxiter": 600, "gtol": 1e-7})
        beta = offset + basis @ fit.x
        criterion, gradient = restricted(fit.x)
        if not np.isfinite(criterion) or np.linalg.norm(gradient, ord=np.inf) > 2e-5:
            raise RuntimeError(f"Firth optimization failed: {fit.message}, max score {np.max(np.abs(gradient))}")
        return beta, float(criterion)

    def comparison(self, beta, optimum, contrast):
        effect = float(contrast @ beta)

        def deviance(value):
            _, constrained = self.fit(contrast, [value], beta)
            return max(0.0, 2 * (constrained - optimum))

        lr = deviance(0.0)
        critical = stats.chi2.ppf(0.95, df=1)

        def endpoint(direction):
            distance = 0.4
            while deviance(effect + direction * distance) < critical:
                distance *= 2
                if distance > 128:
                    raise RuntimeError("Unbounded profile interval")
            a, b = sorted((effect, effect + direction * distance))
            return optimize.brentq(lambda value: deviance(value) - critical, a, b, xtol=1e-7)

        return {"odds_ratio": math.exp(effect), "ci": [math.exp(endpoint(-1)), math.exp(endpoint(1))],
                "p": float(stats.chi2.sf(lr, df=1))}


def overlap(rows, grouping):
    observed = collections.defaultdict(set)
    for row in rows:
        observed[grouping(row)].add(row["fst"])
    keys = {key for key, types in observed.items() if types == set(TYPES)}
    return [row for row in rows if grouping(row) in keys], len(keys)


def adjusted(rows, pairwise=True):
    labels = sorted({row["label"] for row in rows})
    sources = sorted({row["source"] for row in rows})
    if not labels or {row["fst"] for row in rows} != set(TYPES) or {row["miss"] for row in rows} != {0, 1}:
        raise ValueError("Insufficient common support for adjusted analysis")
    columns = [np.ones(len(rows)), *[np.array([row["fst"] == fst for row in rows], dtype=float) for fst in (4, 5)]]
    columns.extend(np.array([row["label"] == name for row in rows], dtype=float) for name in labels[1:])
    x = np.column_stack(columns)
    for source in sources[1:]:
        with_source = np.column_stack([x, [row["source"] == source for row in rows]])
        if np.linalg.matrix_rank(with_source) > x.shape[1]:
            x = with_source
    if np.linalg.matrix_rank(x) != x.shape[1]:
        raise ValueError("The group coefficients are not identifiable")
    fit = FirthModel(x, np.array([row["miss"] for row in rows]))
    beta, optimum = fit.fit()
    constraints = np.eye(fit.p)[1:3, :]
    _, null = fit.fit(constraints, [0, 0], beta)
    chi_square = max(0.0, 2 * (null - optimum))
    comparisons = []
    for fst, ref in PAIRS:
        contrast = np.zeros(fit.p)
        if fst != 3:
            contrast[fst - 3] += 1
        if ref != 3:
            contrast[ref - 3] -= 1
        comparison = fit.comparison(beta, optimum, contrast) if pairwise else {"odds_ratio": math.exp(float(contrast @ beta))}
        comparisons.append({"fst": fst, "ref": ref, **comparison})
    if pairwise:
        maximum = 0.0
        for index, comparison in enumerate(sorted(comparisons, key=lambda row: row["p"])):
            maximum = max(maximum, min(1.0, (3 - index) * comparison["p"]))
            comparison["holm_p"] = maximum
    return {
        "n": len(rows), "diseases": len(labels), "fst_counts": dict(collections.Counter(row["fst"] for row in rows)),
        "source_counts": dict(collections.Counter(row["source"] for row in rows)),
        "statistic": chi_square, "df": 2, "p": float(stats.chi2.sf(chi_square, df=2)), "comparisons": comparisons,
    }


def main():
    parser = argparse.ArgumentParser(description="Analyze image-level miss rates and Fitzpatrick contrasts.")
    parser.add_argument("--run-dir", required=True, type=Path)
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    manifest = {row["id"]: row for row in read_csv(ROOT / "manifest.csv") if row["split"] == "test"}
    metadata = {row["md5hash"]: row for row in read_csv(ROOT / "clean.csv")}
    rows = read_csv(run_dir / "predictions.csv")
    assert len(rows) == len(manifest) == len({row["id"] for row in rows})
    assert set(manifest) == {row["id"] for row in rows}
    for row in rows:
        expected = manifest[row["id"]]
        assert all(row[key] == expected[key] for key in ("label", "fst", "source", "split"))
        row["miss"] = int(row["miss"])
        assert row["miss"] == int(row["label"] != row["prediction"])
        row["fst"] = int(row["fst"])
        if not row["source"]:
            original_identifier = metadata[row["id"]]["url_alphanum"].lower()
            if original_identifier.startswith(("httpwwwdermaamincom", "httpswwwdermaamincom")):
                row["source"] = "DermaAmin"
            elif original_identifier.startswith(("httpatlasdermatologicocombr", "httpsatlasdermatologicocombr",
                                                 "httpwwwatlasdermatologicocombr", "httpswwwatlasdermatologicocombr")):
                row["source"] = "Atlas Dermatologico"

    by_fst = {}
    for fst in range(7):
        group = [row for row in rows if row["fst"] == fst]
        misses = sum(row["miss"] for row in group)
        correct = len(group) - misses
        by_fst[fst] = {"miss": estimate(misses, len(group)), "sensitivity": estimate(correct, len(group)),
                      "diseases": len({row["label"] for row in group})}

    table = np.array([[by_fst[fst]["sensitivity"]["count"], by_fst[fst]["miss"]["count"]] for fst in TYPES])
    chi = stats.chi2_contingency(table, correction=False)
    unadjusted = {"test": "Pearson", "statistic": float(chi.statistic), "df": int(chi.dof),
                  "p": float(chi.pvalue), "min_expected": float(chi.expected_freq.min())}
    if chi.expected_freq.min() < 5:
        unadjusted.update(test="Fisher–Freeman–Halton", p=exact_3x2(table))

    focal = [row for row in rows if row["fst"] in TYPES]
    with_source = [row for row in focal if row["source"]]
    main_rows, _ = overlap(with_source, lambda row: row["label"])
    sensitivity_rows, n_joint_strata = overlap(with_source, lambda row: (row["label"], row["source"]))
    main = adjusted(main_rows)
    sensitivity = adjusted(sensitivity_rows, pairwise=False)
    sensitivity["joint_strata"] = n_joint_strata
    report = {
        "n_test": len(rows), "total_correct": sum(1 - row["miss"] for row in rows),
        "by_fst": by_fst, "primary_groups_n": len(focal),
        "test_source_counts": dict(collections.Counter(row["source"] or "Unknown" for row in rows)),
        "test_source_recovered_from_filename": sum(not manifest[row["id"]]["source"] and bool(row["source"]) for row in rows),
        "unadjusted": unadjusted,
        "main": main,
        "sensitivity": sensitivity,
    }
    (run_dir / "analysis.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()

