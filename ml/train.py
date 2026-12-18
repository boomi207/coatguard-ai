"""CoatGuard AI - model training and evaluation.

What this script does (in order):
  1. Runs the dataset audit. If the data is not good enough it STOPS (no fake model).
  2. Splits the real images into train / validation / test (stratified, seeded).
  3. Trains a small pretrained CNN (MobileNetV3-small, transfer learning, CPU friendly).
  4. Picks the best epoch using the VALIDATION set only.
  5. Evaluates ONCE on the untouched TEST set: accuracy, precision, recall, F1,
     confusion matrix.
  6. Saves the model, the metrics and the exact train/val/test file lists.

Usage (from the project folder, .venv active):
    python ml/train.py
    python ml/train.py --epochs 20 --finetune
"""

import argparse
import json
import random
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_dataset as ad  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_NAME = "coatguard_model.pt"
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--data-dir", default=str(ad.DEFAULT_DATA_DIR))
    p.add_argument("--out-dir", default=str(PROJECT_ROOT / "models"))
    p.add_argument("--epochs", type=int, default=15)
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--image-size", type=int, default=224)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--patience", type=int, default=5, help="stop if validation F1 does not improve")
    p.add_argument("--finetune", action="store_true", help="also train the CNN body (slower, can be better)")
    p.add_argument("--no-pretrained", action="store_true", help="do NOT use ImageNet weights (testing only)")
    p.add_argument("--allow-near-duplicates", action="store_true")
    return p.parse_args()


def collect_samples(report: dict, root: Path):
    """(path, class_index) for every VALID image found by the audit."""
    class_names = list(ad.CLASS_FOLDERS.values())
    samples = []
    for folder, label in ad.CLASS_FOLDERS.items():
        entry = report["classes"].get(folder)
        if not entry:
            continue
        for name in entry["files"]:
            samples.append((root / folder / name, class_names.index(label)))
    return samples, class_names


def split_samples(samples, seed):
    """70% train / 15% validation / 15% test, keeping class proportions."""
    from sklearn.model_selection import train_test_split

    labels = [y for _, y in samples]
    train, rest = train_test_split(samples, test_size=0.30, stratify=labels, random_state=seed)
    rest_labels = [y for _, y in rest]
    val, test = train_test_split(rest, test_size=0.50, stratify=rest_labels, random_state=seed)
    return train, val, test


def main() -> int:
    args = parse_args()
    root = Path(args.data_dir)
    out_dir = Path(args.out_dir)

    # ---- 1. data gate -------------------------------------------------
    if not root.is_dir():
        print(f"Folder not found: {root}\nRun: python ml\\audit_dataset.py --init")
        return 1
    report = ad.audit(root)
    ad.print_report(report)
    if report["status"] == "NOT READY":
        print("TRAINING STOPPED. The dataset is not ready, so no model was trained.")
        print("Add more real labelled photographs, then run this script again.")
        return 2
    if report["problems"]:
        print("TRAINING STOPPED. Fix the PROBLEM lines above (exact duplicates) first.")
        return 2
    near = [w for w in report["warnings"] if w.startswith("NEAR DUPLICATE")]
    if near and not args.allow_near_duplicates:
        print("TRAINING STOPPED. Near-duplicate images can end up in both the training and "
              "test sets and make the results look better than they are.")
        print("Remove the near-duplicates, or add --allow-near-duplicates if you are sure.")
        return 2

    # ---- imports that need PyTorch (after the gate, so the gate works without it)
    import numpy as np
    import torch
    from PIL import Image
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
    from torch import nn
    from torch.utils.data import DataLoader, Dataset
    from torchvision import models, transforms

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    samples, class_names = collect_samples(report, root)
    train_s, val_s, test_s = split_samples(samples, args.seed)
    print(f"Images: {len(samples)} total -> train {len(train_s)}, validation {len(val_s)}, test {len(test_s)}")
    print(f"Device: {device}")

    size = args.image_size
    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(size, scale=(0.8, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomRotation(10),
        transforms.ColorJitter(brightness=0.15, contrast=0.15),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])
    eval_tf = transforms.Compose([
        transforms.Resize((size, size)),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])

    class ImageSet(Dataset):
        def __init__(self, items, tf):
            self.items, self.tf = items, tf

        def __len__(self):
            return len(self.items)

        def __getitem__(self, i):
            path, y = self.items[i]
            with Image.open(path) as img:
                return self.tf(img.convert("RGB")), y

    train_dl = DataLoader(ImageSet(train_s, train_tf), batch_size=args.batch_size, shuffle=True, num_workers=0)
    val_dl = DataLoader(ImageSet(val_s, eval_tf), batch_size=args.batch_size, num_workers=0)
    test_dl = DataLoader(ImageSet(test_s, eval_tf), batch_size=args.batch_size, num_workers=0)

    # ---- 3. model -----------------------------------------------------
    pretrained = not args.no_pretrained
    try:
        weights = models.MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
        model = models.mobilenet_v3_small(weights=weights)
    except Exception as error:  # download problem
        print(f"Could not load pretrained weights: {error}")
        print("Check your internet connection and run again (training from scratch is not done silently).")
        return 3
    model.classifier[3] = nn.Linear(model.classifier[3].in_features, len(class_names))
    if not args.finetune:
        for p in model.features.parameters():
            p.requires_grad = False
    model.to(device)

    counts = np.bincount([y for _, y in train_s], minlength=len(class_names)).astype(float)
    class_weights = torch.tensor(counts.sum() / (len(class_names) * np.maximum(counts, 1)), dtype=torch.float32)
    loss_fn = nn.CrossEntropyLoss(weight=class_weights.to(device))
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=args.lr)

    def predict(dl):
        model.eval()
        ys, ps, confs = [], [], []
        with torch.no_grad():
            for x, y in dl:
                probs = torch.softmax(model(x.to(device)), dim=1).cpu()
                conf, pred = probs.max(dim=1)
                ys += y.tolist()
                ps += pred.tolist()
                confs += conf.tolist()
        return ys, ps, confs

    # ---- 4. training loop (validation only decides the best epoch) ----
    best_f1, best_state, best_epoch, waited = -1.0, None, 0, 0
    for epoch in range(1, args.epochs + 1):
        model.train()
        total = 0.0
        for x, y in train_dl:
            optimizer.zero_grad()
            loss = loss_fn(model(x.to(device)), y.to(device))
            loss.backward()
            optimizer.step()
            total += loss.item() * len(y)
        vy, vp, _ = predict(val_dl)
        vf1 = f1_score(vy, vp, average="macro", zero_division=0)
        print(f"Epoch {epoch:>2}/{args.epochs}  train loss {total / len(train_s):.4f}  "
              f"validation accuracy {accuracy_score(vy, vp):.3f}  validation macro-F1 {vf1:.3f}")
        if vf1 > best_f1:
            best_f1, best_epoch, waited = vf1, epoch, 0
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        else:
            waited += 1
            if waited >= args.patience:
                print("Validation F1 stopped improving. Stopping early.")
                break
    model.load_state_dict(best_state)
    print(f"Best epoch: {best_epoch} (validation macro-F1 {best_f1:.3f})")

    # ---- 5. final evaluation on the untouched test set ---------------
    ty, tp, tc = predict(test_dl)
    labels = list(range(len(class_names)))
    cm = confusion_matrix(ty, tp, labels=labels)
    rep = classification_report(ty, tp, labels=labels, target_names=class_names,
                                output_dict=True, zero_division=0)
    test_support = {class_names[i]: int(cm[i].sum()) for i in labels}
    adequate = (min(report["counts"].values()) >= ad.RECOMMENDED and min(test_support.values()) >= 15)
    reliability = ("Evaluated on a reasonably sized test set." if adequate else
                   "TRIAL MODEL - NOT RELIABLE. The data / test set is too small for these numbers "
                   "to be trusted. Do not use it for real quality decisions.")

    metrics = {
        "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "pretrained_imagenet_weights": pretrained,
        "architecture": "mobilenet_v3_small",
        "finetuned_body": bool(args.finetune),
        "image_size": size,
        "seed": args.seed,
        "dataset_counts_per_class": report["counts"],
        "split_sizes": {"train": len(train_s), "validation": len(val_s), "test": len(test_s)},
        "best_epoch": best_epoch,
        "validation_macro_f1": round(best_f1, 4),
        "test_accuracy": round(float(accuracy_score(ty, tp)), 4),
        "test_macro_precision": round(rep["macro avg"]["precision"], 4),
        "test_macro_recall": round(rep["macro avg"]["recall"], 4),
        "test_macro_f1": round(rep["macro avg"]["f1-score"], 4),
        "per_class": {n: {k: round(rep[n][k], 4) for k in ("precision", "recall", "f1-score")}
                      | {"test_images": int(rep[n]["support"])} for n in class_names},
        "confusion_matrix_rows_true_cols_predicted": cm.tolist(),
        "class_names": class_names,
        "reliability_note": reliability,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    torch.save({
        "state_dict": model.state_dict(),
        "class_names": class_names,
        "image_size": size,
        "mean": IMAGENET_MEAN,
        "std": IMAGENET_STD,
        "architecture": "mobilenet_v3_small",
        "trained_at": metrics["trained_at"],
        "reliability_note": reliability,
    }, out_dir / MODEL_NAME)
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (out_dir / "split.json").write_text(json.dumps({
        "train": [str(p.relative_to(root)) for p, _ in train_s],
        "validation": [str(p.relative_to(root)) for p, _ in val_s],
        "test": [str(p.relative_to(root)) for p, _ in test_s],
    }, indent=2), encoding="utf-8")
    with open(out_dir / "confusion_matrix.csv", "w", encoding="utf-8") as f:
        f.write("true \\ predicted," + ",".join(class_names) + "\n")
        for name, row in zip(class_names, cm.tolist()):
            f.write(name + "," + ",".join(map(str, row)) + "\n")

    print("\n" + "=" * 60 + "\nTEST SET RESULTS (images the model never saw)\n" + "=" * 60)
    print(f"Accuracy: {metrics['test_accuracy']:.3f}   macro precision {metrics['test_macro_precision']:.3f}   "
          f"macro recall {metrics['test_macro_recall']:.3f}   macro F1 {metrics['test_macro_f1']:.3f}\n")
    print(f"{'class':<24}{'precision':>10}{'recall':>9}{'F1':>8}{'images':>8}")
    for n in class_names:
        m = metrics["per_class"][n]
        print(f"{n:<24}{m['precision']:>10.3f}{m['recall']:>9.3f}{m['f1-score']:>8.3f}{m['test_images']:>8}")
    print("\nConfusion matrix (rows = true class, columns = predicted class):")
    for name, row in zip(class_names, cm.tolist()):
        print(f"  {name:<24}{row}")
    print(f"\n{reliability}")
    print(f"Saved to {out_dir}: {MODEL_NAME}, metrics.json, confusion_matrix.csv, split.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())