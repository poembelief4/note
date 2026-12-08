import collections
import concurrent.futures
import csv
import hashlib
import io
import json
import random
import re
import urllib.parse
import zipfile
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1] / "data"
DATA = ROOT / "images"
SEED = 20261130
PARTITIONS = ("train", "val", "test")
RATIOS = (0.60, 0.15, 0.25)
SIZE = 256
HASH_NAME = re.compile(r"^([0-9a-f]{32})\.(?:jpg|jpeg|png)$", re.IGNORECASE)


def read_table(filename):
    with (ROOT / filename).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def skin_type(value):
    return int(value) if value in {"1", "2", "3", "4", "5", "6"} else 0


def image_source(url):
    host = urllib.parse.urlsplit(url.strip()).hostname or ""
    host = host.lower().removeprefix("www.")
    if host == "dermaamin.com":
        return "DermaAmin"
    if host == "atlasdermatologico.com.br":
        return "Atlas Dermatologico"
    return ""


def split_counts(total):
    ideals = [ratio * total for ratio in RATIOS]
    counts = [int(value) for value in ideals]
    for index in sorted(range(3), key=lambda i: ideals[i] - counts[i], reverse=True)[:total - sum(counts)]:
        counts[index] += 1
    return counts


def allocate(rows, rng):
    rng.shuffle(rows)
    indices = [0, *split_counts(len(rows))]
    for index, partition in enumerate(PARTITIONS):
        start = sum(indices[: index + 1])
        for row in rows[start : start + indices[index + 1]]:
            row["split"] = partition


def main():
    baseline = read_table("full_metadata.csv")
    clean = read_table("clean.csv")
    assert len(baseline) == 16577 and len(clean) == 11394
    assert len({row["md5hash"] for row in clean}) == len(clean)
    assert set(row["md5hash"] for row in clean) <= set(row["md5hash"] for row in baseline)
    DATA.mkdir(exist_ok=True)
    members = {}
    with zipfile.ZipFile(ROOT / "fitzpatrick17k-complete.zip") as archive:
        for info in archive.infolist():
            match = HASH_NAME.fullmatch(info.filename.rsplit("/", 1)[-1])
            if match:
                key = match.group(1).lower()
                if key in members:
                    raise ValueError(f"Duplicate ZIP member for {key}")
                members[key] = info

    # ZipFile reads are serial here. CPU workers only decode and resize verified bytes.
    def read_clean_content():
        with zipfile.ZipFile(ROOT / "fitzpatrick17k-complete.zip") as archive:
            for row in clean:
                key = row["md5hash"].lower()
                yield row, archive.read(members[key]) if key in members else None

    def decode(item):
        row, content = item
        key = row["md5hash"].lower()
        if content is None:
            return row, "missing"
        if key != hashlib.md5(content, usedforsecurity=False).hexdigest():
            return row, "hash_mismatch"
        try:
            with Image.open(io.BytesIO(content)) as source:
                source.load()
                image = ImageOps.exif_transpose(source).convert("RGB")
                width, height = image.size
                scale = SIZE / min(width, height)
                target_size = (max(1, round(width * scale)), max(1, round(height * scale)))
                image.resize(target_size, Image.Resampling.BILINEAR).save(DATA / f"{key}.png", compress_level=1)
            return row, "accepted"
        except (OSError, ValueError, Image.DecompressionBombError):
            return row, "undecodable"

    status = collections.Counter()
    accepted = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as workers:
        iterator = iter(read_clean_content())
        while True:
            batch = []
            for _ in range(128):
                item = next(iterator, None)
                if item is None:
                    break
                batch.append(item)
            if not batch:
                break
            for row, result in workers.map(decode, batch):
                status[result] += 1
                if result == "accepted":
                    accepted.append({
                        "id": row["md5hash"].lower(),
                        "label": row["label"].strip(),
                        "fst": skin_type(row["fitzpatrick"]),
                        "source": image_source(row["url"]),
                        "split": "",
                    })
            if sum(status.values()) % 2048 == 0:
                print(f"Checked {sum(status.values())} of {len(clean)} images", flush=True)

    by_disease_and_fst = collections.defaultdict(list)
    for row in accepted:
        assert row["label"]
        by_disease_and_fst[row["label"], row["fst"]].append(row)
    scarce = collections.defaultdict(list)
    rng = random.Random(SEED)
    for (label, fst), group in sorted(by_disease_and_fst.items()):
        group.sort(key=lambda row: row["id"])
        if min(split_counts(len(group))) == 0:
            scarce[label].extend(group)
        else:
            allocate(group, rng)
    for label, rows in sorted(scarce.items()):
        allocate(rows, rng)
    assert {row["label"] for row in accepted if row["split"] == "train"} == {row["label"] for row in accepted}
    assert all(row["split"] in PARTITIONS for row in accepted)
    accepted.sort(key=lambda row: row["id"])
    with (ROOT / "manifest.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["id", "label", "fst", "source", "split"])
        writer.writeheader()
        writer.writerows(accepted)

    result = {
        "original_labels": len(baseline),
        "archive_hash_named_images": len(members),
        "clean_labels": len(clean),
        "clean_availability": dict(status),
        "analyzed": len(accepted),
        "diseases": len({row["label"] for row in accepted}),
        "split": dict(collections.Counter(row["split"] for row in accepted)),
        "source": dict(collections.Counter(row["source"] or "unknown" for row in accepted)),
        "fst_split": {part: dict(collections.Counter(row["fst"] for row in accepted if row["split"] == part)) for part in PARTITIONS},
        "original_fst": dict(collections.Counter(skin_type(row["fitzpatrick"]) for row in baseline)),
        "clean_metadata_fst": dict(collections.Counter(skin_type(row["fitzpatrick"]) for row in clean)),
    }
    (ROOT / "preparation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)

if __name__ == "__main__":
    main()


