"""Loads the trained CoatGuard model (if one exists) and predicts on an image.

If models/coatguard_model.pt does not exist, nothing is predicted and the app
says "model not trained". No prediction is ever invented.
"""

from __future__ import annotations

import io
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = PROJECT_ROOT / "models" / "coatguard_model.pt"

_cache: dict = {"mtime": None, "bundle": None}


class ModelNotAvailable(Exception):
    """No usable trained model."""


def _metrics_summary() -> dict:
    import json

    path = MODEL_PATH.parent / "metrics.json"
    if not path.is_file():
        return {}
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: m.get(k) for k in ("test_accuracy", "test_macro_f1", "split_sizes", "dataset_counts_per_class")}


def _load():
    """Load (and cache) the model. Reloads automatically after retraining."""
    if not MODEL_PATH.is_file():
        raise ModelNotAvailable("No trained model found. Train one with: python ml\\train.py")
    mtime = MODEL_PATH.stat().st_mtime
    if _cache["bundle"] is not None and _cache["mtime"] == mtime:
        return _cache["bundle"]
    try:
        import torch
        from torch import nn
        from torchvision import models
    except ImportError as error:
        raise ModelNotAvailable(f"PyTorch is not installed: {error}") from error

    try:
        checkpoint = torch.load(MODEL_PATH, map_location="cpu", weights_only=True)
        class_names = checkpoint["class_names"]
        model = models.mobilenet_v3_small(weights=None)
        model.classifier[3] = nn.Linear(model.classifier[3].in_features, len(class_names))
        model.load_state_dict(checkpoint["state_dict"])
        model.eval()
    except Exception as error:  # damaged or incompatible file
        raise ModelNotAvailable(f"Model file could not be loaded: {error}") from error

    bundle = {"model": model, "checkpoint": checkpoint, "class_names": class_names}
    _cache.update(mtime=mtime, bundle=bundle)
    return bundle


def model_status() -> dict:
    """Describe the model without exposing any prediction."""
    try:
        b = _load()
    except ModelNotAvailable as error:
        return {"available": False, "reason": str(error)}
    c = b["checkpoint"]
    note = c.get("reliability_note", "")
    return {
        "available": True,
        "version": c.get("trained_at", "unknown"),
        "architecture": c.get("architecture"),
        "classes": b["class_names"],
        "reliable": not note.upper().startswith("TRIAL"),
        "reliability_note": note,
        "metrics": _metrics_summary(),
    }


def predict(image_bytes: bytes) -> dict:
    """Run the real model on one image. Raises ModelNotAvailable if there is none."""
    b = _load()
    import torch
    from PIL import Image, ImageOps
    from torchvision import transforms

    c = b["checkpoint"]
    size = c.get("image_size", 224)
    tf = transforms.Compose([
        transforms.Resize((size, size)),
        transforms.ToTensor(),
        transforms.Normalize(c.get("mean", [0.485, 0.456, 0.406]), c.get("std", [0.229, 0.224, 0.225])),
    ])
    with Image.open(io.BytesIO(image_bytes)) as img:
        x = tf(ImageOps.exif_transpose(img).convert("RGB")).unsqueeze(0)
    with torch.no_grad():
        probs = torch.softmax(b["model"](x), dim=1)[0].tolist()

    best = max(range(len(probs)), key=probs.__getitem__)
    note = c.get("reliability_note", "")
    return {
        "prediction": b["class_names"][best],
        "confidence": round(probs[best], 4),
        "probabilities": {n: round(p, 4) for n, p in zip(b["class_names"], probs)},
        "model_version": c.get("trained_at", "unknown"),
        "reliable": not note.upper().startswith("TRIAL"),
        "reliability_note": note,
    }