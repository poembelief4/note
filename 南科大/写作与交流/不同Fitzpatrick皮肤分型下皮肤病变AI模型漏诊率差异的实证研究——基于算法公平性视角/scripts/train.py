import argparse
import concurrent.futures
import csv
import math
import hashlib
import json
import platform
import random
import time
from pathlib import Path

import numpy as np
import torch
import torchvision
from PIL import Image
from torchvision import models

ROOT = Path(__file__).resolve().parents[1] / "data"
SEED = 20261130
BATCH_SIZE = 32
EPOCHS = 30
LEARNING_RATE = 3e-4
WEIGHT_DECAY = 0.01
WORKERS = 8


def random_crop(image, rng):
    width, height = image.size
    area = width * height
    for _ in range(10):
        target = area * rng.uniform(0.8, 1.0)
        aspect = math.exp(rng.uniform(math.log(0.75), math.log(4 / 3)))
        crop_w, crop_h = round(math.sqrt(target * aspect)), round(math.sqrt(target / aspect))
        if 0 < crop_w <= width and 0 < crop_h <= height:
            x, y = rng.randint(0, width - crop_w), rng.randint(0, height - crop_h)
            image = image.crop((x, y, x + crop_w, y + crop_h))
            break
    else:
        crop_w, crop_h = min(width, round(height * (4 / 3))), min(height, round(width / 0.75))
        x, y = (width - crop_w) // 2, (height - crop_h) // 2
        image = image.crop((x, y, x + crop_w, y + crop_h))
    image = image.resize((224, 224), Image.Resampling.BILINEAR)
    if rng.random() < 0.5:
        image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return image


class ImageBatches:
    def __init__(self, rows, label_ids, augment):
        self.rows = rows
        self.label_ids = label_ids
        self.augment = augment
        self.round = 0

    def __iter__(self):
        self.round += 1
        indices = list(range(len(self.rows)))
        rng = random.Random(SEED + self.round)
        if self.augment:
            rng.shuffle(indices)
        groups = [indices[i : i + BATCH_SIZE] for i in range(0, len(indices), BATCH_SIZE)]

        def read_image(index):
            row = self.rows[index]
            with Image.open(ROOT / "images" / f'{row["id"]}.png') as file:
                image = file.convert("RGB")
                if self.augment:
                    image = random_crop(image, random.Random(SEED * self.round + index))
                else:
                    width, height = image.size
                    x, y = round((width - 224) / 2), round((height - 224) / 2)
                    image = image.crop((x, y, x + 224, y + 224))
                return np.asarray(image)

        with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as decoders:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as prefetch:
                def load_group(group):
                    pixels = np.stack(list(decoders.map(read_image, group)))
                    labels = [self.label_ids[self.rows[index]["label"]] for index in group]
                    return torch.from_numpy(pixels), torch.tensor(labels, dtype=torch.int64)

                next_group = prefetch.submit(load_group, groups[0])
                for pos in range(len(groups)):
                    ready = next_group.result()
                    if pos + 1 < len(groups):
                        next_group = prefetch.submit(load_group, groups[pos + 1])
                    yield ready


def epoch(model, batches, device, n_classes, optimizer=None, collect=False):
    training = optimizer is not None
    model.train(training)
    confusion = torch.zeros(n_classes**2, dtype=torch.int64, device=device)
    total_loss = torch.zeros((), dtype=torch.float32, device=device)
    predictions = []
    mean = torch.tensor([0.485, 0.456, 0.406], device=device).reshape(1, 3, 1, 1)
    sd = torch.tensor([0.229, 0.224, 0.225], device=device).reshape(1, 3, 1, 1)
    with torch.set_grad_enabled(training):
        for batch_index, (inputs, expected) in enumerate(batches, start=1):
            inputs = inputs.to(device).permute(0, 3, 1, 2).float().div_(255).sub_(mean).div_(sd)
            if training and batches.round == 1 and batch_index in (1, 50, 100, 150, 200):
                print(f"First epoch: batch {batch_index}", flush=True)
            expected = expected.to(device, non_blocking=True)
            if training:
                optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                logits = model(inputs)
                loss = torch.nn.functional.cross_entropy(logits, expected)
            if training:
                loss.backward()
                optimizer.step()
            predicted = logits.detach().argmax(dim=1)
            confusion += torch.bincount(expected * n_classes + predicted, minlength=n_classes**2)
            total_loss += loss.detach() * len(expected)
            if collect:
                predictions.extend(predicted.cpu().tolist())
    counts = confusion.cpu().reshape(n_classes, n_classes).numpy()
    actual = counts.sum(axis=1)
    predicted = counts.sum(axis=0)
    tp = counts.diagonal()
    observed = actual > 0
    macro_f1 = float((2 * tp[observed] / (actual[observed] + predicted[observed])).mean())
    return {
        "accuracy": float(tp.sum() / counts.sum()),
        "macro_f1": macro_f1,
        "loss": float(total_loss.cpu() / counts.sum()),
        "n_observed_classes": int(observed.sum()),
    }, predictions


def main():
    parser = argparse.ArgumentParser(description="Train and evaluate ResNet-18 on the Fitzpatrick17k-C split.")
    parser.add_argument("--run-dir", required=True, type=Path)
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    if (run_dir / "history.json").exists():
        raise FileExistsError(f"Training already exists in {run_dir}")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    if not torch.cuda.is_bf16_supported():
        raise RuntimeError("This run is configured for a BF16-capable GPU")
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)
    torch.set_num_threads(4)
    torch.backends.cudnn.benchmark = True
    torch.set_float32_matmul_precision("high")

    with (ROOT / "manifest.csv").open(encoding="utf-8", newline="") as stream:
        manifest = list(csv.DictReader(stream))
    parts = {part: [row for row in manifest if row["split"] == part] for part in ("train", "val", "test")}
    labels = sorted({row["label"] for row in parts["train"]})
    label_ids = {label: index for index, label in enumerate(labels)}
    assert set(labels) == {row["label"] for row in manifest}

    train = ImageBatches(parts["train"], label_ids, augment=True)
    validation = ImageBatches(parts["val"], label_ids, augment=False)
    test = ImageBatches(parts["test"], label_ids, augment=False)
    device = torch.device("cuda")

    weight = ROOT / "resnet18-complete.pth"
    with weight.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == "f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec"
    model = models.resnet18(weights=None)
    model.load_state_dict(torch.load(weight, map_location="cpu", weights_only=True))
    model.fc = torch.nn.Linear(model.fc.in_features, len(labels))
    model.to(device=device, memory_format=torch.channels_last)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)

    history = []
    checkpoint = run_dir / "selected.pt"
    best_key = None
    start = time.perf_counter()
    print(f"Training on {device}, {len(parts['train'])} images, {EPOCHS} epochs", flush=True)
    for current in range(1, EPOCHS + 1):
        training, _ = epoch(model, train, device, len(labels), optimizer)
        score, _ = epoch(model, validation, device, len(labels))
        ranking = (score["macro_f1"], -score["loss"])
        if best_key is None or ranking > best_key:
            best_key = ranking
            best_epoch = current
            torch.save(model.state_dict(), checkpoint)
        row = {"epoch": current, "train": training, "validation": score, "latest_selected_epoch": best_epoch}
        history.append(row)
        (run_dir / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
        print(
            f"Epoch {current:02d}/{EPOCHS}: validation macro F1={score['macro_f1']:.5f}, "
            f"best={best_epoch}, elapsed={time.perf_counter()-start:.1f}s",
            flush=True,
        )

    model.load_state_dict(torch.load(checkpoint, map_location=device, weights_only=True))
    test_metrics, prediction = epoch(model, test, device, len(labels), collect=True)
    assert len(prediction) == len(parts["test"])
    with (run_dir / "predictions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["id", "label", "fst", "source", "split", "prediction", "miss"])
        writer.writeheader()
        for row, index in zip(parts["test"], prediction, strict=True):
            writer.writerow({**row, "prediction": labels[index], "miss": int(labels[index] != row["label"])})
    result = {
        "test": test_metrics,
        "validation_selected": history[best_epoch - 1]["validation"],
        "selected_epoch": best_epoch,
        "epochs": EPOCHS,
        "batch_size": BATCH_SIZE,
        "seed": SEED,
        "learning_rate": LEARNING_RATE,
        "weight_decay": WEIGHT_DECAY,
        "elapsed_seconds": time.perf_counter() - start,
        "gpu": torch.cuda.get_device_name(),
        "pytorch": str(torch.__version__),
        "torchvision": torchvision.__version__,
        "python": platform.python_version(),
    }
    (run_dir / "model_metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)

if __name__ == "__main__":
    main()

