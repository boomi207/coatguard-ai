"""CoatGuard AI - dataset audit.

Checks whether the labelled images are good enough to train a model.
It NEVER invents or copies data. It only reads and reports.

Usage (from the project folder, with .venv active):
    python ml/audit_dataset.py --init            # create the empty training_data folders
    python ml/audit_dataset.py                   # audit training_data/
    python ml/audit_dataset.py --path dataset_prepared   # audit any other folder
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, UnidentifiedImageError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = PROJECT_ROOT / "training_data"
REPORT_PATH = PROJECT_ROOT / "reports" / "dataset_audit.json"

# folder name -> class label (must match the database / app classes)
CLASS_FOLDERS = {
    "clean": "Clean (No Defect)",
    "scratches": "Surface Scratches",
    "chips": "Paint Chips",
    "scuffs": "Surface Scuffs",
    "mixed": "Mixed Surface Defects",
}

MIN_TRIAL = 20     # below this per class: training is blocked
RECOMMENDED = 100  # below this per class: results will be unreliable
MIN_SIDE = 224     # smaller images are upscaled for the model -> warn
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}
REAL_FORMATS = {"JPEG": {".jpg", ".jpeg"}, "PNG": {".png"}}


def dhash(img: Image.Image, size: int = 8) -> int:
    """Tiny perceptual hash: near-identical pictures give nearly equal hashes."""
    small = img.convert("L").resize((size + 1, size))
    px = list(small.tobytes())
    bits = 0
    for row in range(size):
        for col in range(size):
            left, right = px[row * (size + 1) + col], px[row * (size + 1) + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return bits


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def load_excludes(root: Path) -> set[str]:
    """Optional file <root>/EXCLUDE.txt: one file name per line (e.g. AI-generated images)."""
    path = root / "EXCLUDE.txt"
    if not path.is_file():
        return set()
    return {
        line.strip().lower()
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines()
        if line.strip() and not line.startswith("#")
    }


def audit(root: Path) -> dict:
    excludes = load_excludes(root)
    folders = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    report = {
        "root": str(root),
        "classes": {},
        "unmapped_folders": [],
        "problems": [],
        "warnings": [],
    }
    seen_sha: dict[str, str] = {}
    hashes: list[tuple[int, str]] = []

    for folder in folders:
        label = CLASS_FOLDERS.get(folder.name.lower())
        if label is None:
            report["unmapped_folders"].append(folder.name)
        entry = {"label": label, "valid": 0, "excluded": [], "unreadable": [], "small": [],
                 "extension_mismatch": [], "files": []}

        for path in sorted(folder.iterdir()):
            if not path.is_file() or path.name.upper() == "EXCLUDE.TXT" or path.name == ".gitkeep":
                continue
            rel = f"{folder.name}/{path.name}"
            if path.suffix.lower() not in IMAGE_SUFFIXES:
                entry["unreadable"].append(f"{rel} (not a jpg/png)")
                continue
            if path.name.lower() in excludes:
                entry["excluded"].append(f"{rel} (listed in EXCLUDE.txt)")
                continue
            if path.name.lower().startswith("sample_"):
                entry["excluded"].append(f"{rel} (name starts with 'sample_' - generated demo drawing)")
                continue
            try:
                with Image.open(path) as img:
                    fmt, (w, h) = img.format, img.size
                    img.verify()
                with Image.open(path) as img:
                    ph = dhash(img)
            except (UnidentifiedImageError, OSError, ValueError):
                entry["unreadable"].append(f"{rel} (corrupt or not an image)")
                continue

            if fmt in REAL_FORMATS and path.suffix.lower() not in REAL_FORMATS[fmt]:
                entry["extension_mismatch"].append(f"{rel} (really {fmt})")
            if min(w, h) < MIN_SIDE:
                entry["small"].append(f"{rel} ({w}x{h})")

            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            if sha in seen_sha:
                report["problems"].append(f"EXACT DUPLICATE: {rel} == {seen_sha[sha]}")
                continue
            seen_sha[sha] = rel
            hashes.append((ph, rel))
            entry["valid"] += 1
            entry["files"].append(path.name)

        report["classes"][folder.name] = entry

    # near-duplicates (e.g. resized / lightly edited copies) would leak between train and test
    for i in range(len(hashes)):
        for j in range(i + 1, len(hashes)):
            if hamming(hashes[i][0], hashes[j][0]) <= 3:
                report["warnings"].append(f"NEAR DUPLICATE: {hashes[i][1]} ~ {hashes[j][1]}")

    counts = {name: report["classes"].get(name, {}).get("valid", 0) for name in CLASS_FOLDERS}
    report["counts"] = counts
    low = {k: v for k, v in counts.items() if v < MIN_TRIAL}
    weak = {k: v for k, v in counts.items() if MIN_TRIAL <= v < RECOMMENDED}
    if report["unmapped_folders"]:
        report["warnings"].append(
            "Folders that are not one of the 5 class folders: " + ", ".join(report["unmapped_folders"])
        )
    if low:
        report["status"] = "NOT READY"
        report["message"] = (f"Training is blocked: each of the 5 classes needs at least {MIN_TRIAL} "
                             f"real labelled images. Short: {low}")
    elif weak:
        report["status"] = "TRIAL ONLY"
        report["message"] = (f"A trial model can be trained, but results are unreliable. "
                             f"Aim for {RECOMMENDED}+ per class. Below target: {weak}")
    else:
        report["status"] = "READY"
        report["message"] = "Every class meets the recommended size. Check the problems list before training."
    if report["problems"]:
        report["message"] += " Fix the listed problems first."
    return report


def print_report(r: dict) -> None:
    print(f"\nDATASET AUDIT: {r['root']}\n" + "=" * 60)
    for name, e in r["classes"].items():
        tag = e["label"] or "NOT A CLASS FOLDER"
        print(f"\n[{name}]  ->  {tag}\n   valid images: {e['valid']}")
        for key, title in (("excluded", "excluded"), ("unreadable", "unreadable"),
                           ("extension_mismatch", "extension does not match real format"),
                           ("small", f"shorter side < {MIN_SIDE}px")):
            for item in e[key]:
                print(f"   - {title}: {item}")
    print("\nVALID IMAGES PER CLASS (need >= %d each, %d+ recommended):" % (MIN_TRIAL, RECOMMENDED))
    for name, label in CLASS_FOLDERS.items():
        n = r["counts"][name]
        print(f"   {label:<24} {n:>4}   {'OK' if n >= RECOMMENDED else ('trial only' if n >= MIN_TRIAL else 'MISSING DATA')}")
    for p in r["problems"]:
        print("PROBLEM:", p)
    for w in r["warnings"]:
        print("WARNING:", w)
    print(f"\nSTATUS: {r['status']}\n{r['message']}\n")
    print("Note: this tool cannot tell whether a picture is a real photo or AI-generated.")
    print("Only use real photographs of real painted parts. List any others in EXCLUDE.txt.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--path", default=str(DEFAULT_DATA_DIR))
    parser.add_argument("--init", action="store_true", help="create the empty class folders")
    args = parser.parse_args()
    root = Path(args.path)

    if args.init:
        for folder in CLASS_FOLDERS:
            (root / folder).mkdir(parents=True, exist_ok=True)
        print(f"Created class folders in {root}:", ", ".join(CLASS_FOLDERS))
        print("Copy real, correctly labelled photographs into the matching folder.")
        return 0
    if not root.is_dir():
        print(f"Folder not found: {root}\nRun:  python ml/audit_dataset.py --init")
        return 1

    report = audit(root)
    print_report(report)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Report saved: {REPORT_PATH}")
    return 0 if report["status"] != "NOT READY" else 2


if __name__ == "__main__":
    sys.exit(main())