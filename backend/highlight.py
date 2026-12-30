"""Candidate defect regions found with classic image processing (OpenCV).

IMPORTANT: this is NOT an AI result. It only marks places where the colour or
brightness differs strongly from the paint around it. A mark can be a scratch,
a chip, a reflection, a panel edge or dirt. An inspector must decide.
"""

from __future__ import annotations

import math
from io import BytesIO

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_SIDE = 1024        # work on a reduced copy so it is fast and size-independent
MAX_REGIONS = 8
MAX_AREA_PERCENT = 2.0       # a 'defect' covering more of the picture than this is an edge, shadow or reflection
MIN_AREA_FRACTION = 0.00004   # ignore specks smaller than this share of the image


def _decode_oriented_bgr(image_bytes: bytes) -> np.ndarray:
    """Decode to BGR while applying JPEG EXIF orientation for display parity."""
    try:
        with Image.open(BytesIO(image_bytes)) as pil_image:
            oriented = ImageOps.exif_transpose(pil_image).convert("RGB")
            rgb = np.array(oriented, dtype=np.uint8)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise ValueError("Image could not be decoded.") from error
    if rgb.size == 0:
        raise ValueError("Image could not be decoded.")
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def find_candidate_regions(image_bytes: bytes) -> dict:
    """Return candidate regions (boxes in DISPLAYED image pixels) and an overlay PNG."""
    original = _decode_oriented_bgr(image_bytes)

    oh, ow = original.shape[:2]
    scale = min(1.0, MAX_SIDE / max(oh, ow))
    small = cv2.resize(original, (max(1, int(ow * scale)), max(1, int(oh * scale))), interpolation=cv2.INTER_AREA) if scale < 1 else original
    h, w = small.shape[:2]

    # Scratches and chips on dark / coloured paint show up as marks that are
    # BRIGHTER than the paint around them and less colourful (whitish or bare metal).
    # Dark scratches are the opposite polarity: darker than the local paint.
    blurred = cv2.GaussianBlur(small, (3, 3), 0)
    lab = cv2.cvtColor(blurred, cv2.COLOR_BGR2LAB)
    hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)
    lightness = lab[..., 0]
    k = max(31, (min(h, w) // 12) | 1)                   # odd kernel, about 1/12 of the image
    background = cv2.medianBlur(lightness, k)
    brighter = lightness.astype(np.float32) - background.astype(np.float32)

    med = float(np.median(brighter))
    mad = float(np.median(np.abs(brighter - med))) + 1e-6
    threshold = max(med + 10.0 * 1.4826 * mad, 30.0)
    dark_threshold = max(-med + 10.0 * 1.4826 * mad, 25.0)
    pale = hsv[..., 1] < 110                                # not strongly coloured
    bright_core = ((brighter > threshold) & pale).astype(np.uint8) * 255
    dark_core = ((brighter < -dark_threshold) & pale).astype(np.uint8) * 255
    bright_any = (brighter > threshold).astype(np.uint8) * 255
    dark_any = (brighter < -dark_threshold).astype(np.uint8) * 255
    mask = cv2.bitwise_or(bright_core, dark_core)

    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    min_area = MIN_AREA_FRACTION * h * w
    regions = []
    suppressed = []
    for c in contours:
        area = cv2.contourArea(c)
        if area < min_area or 100.0 * area / (h * w) > MAX_AREA_PERCENT:
            continue
        x, y, bw, bh = cv2.boundingRect(c)
        perimeter = cv2.arcLength(c, True)
        circularity = 4.0 * math.pi * area / (perimeter * perimeter) if perimeter > 0 else 0.0
        aspect = min(bw, bh) / max(bw, bh, 1)
        extent = area / max(bw * bh, 1)
        area_percent = 100.0 * area / (h * w)

        local = c - np.array([x, y])
        contour_mask = np.zeros((bh, bw), dtype=np.uint8)
        cv2.fillPoly(contour_mask, [local], 255)

        region_mask = mask[y:y + bh, x:x + bw] > 0
        signed_vals = brighter[y:y + bh, x:x + bw][region_mask]
        if signed_vals.size == 0:
            continue
        signed_mean = float(signed_vals.mean())
        direction = "brighter" if signed_mean >= 0 else "darker"
        contrast = float(np.mean(np.abs(signed_vals)))

        # Conservative fastener/reflection suppression: only near-perfect small
        # circles, or ring-like regions with a contrasting centre (bolt holes).
        kernel_size = max(3, int(round(min(bw, bh) * 0.22)) | 1)
        inner = cv2.erode(contour_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))) if kernel_size > 1 else contour_mask
        light_vals = lightness[y:y + bh, x:x + bw][inner > 0]
        if light_vals.size > 20:
            light_lo, light_hi = np.percentile(light_vals, [10, 90])
            uniform = float(light_hi - light_lo) < 45.0
        else:
            uniform = False
        opposite_core = dark_any if direction == "brighter" else bright_any
        opposite_vals = opposite_core[y:y + bh, x:x + bw][inner > 0]
        contrast_center = opposite_vals.size > 20 and float(opposite_vals.mean()) > 100.0
        perfect_small_circle = (
            circularity >= 0.88
            and 0.85 <= aspect <= 1.18
            and extent >= 0.65
            and area_percent <= 0.8
            and uniform
        )
        ring_fastener = (
            circularity >= 0.72
            and 0.65 <= aspect <= 1.50
            and extent >= 0.50
            and contrast_center
        )
        if perfect_small_circle or ring_fastener:
            suppressed.append({
                "x": int(x / scale), "y": int(y / scale),
                "width": int(bw / scale), "height": int(bh / scale),
                "area_percent": round(area_percent, 3),
                "direction": direction,
                "reason": "fastener_or_reflection_like",
            })
            continue

        regions.append({
            "x": int(x / scale), "y": int(y / scale),
            "width": int(bw / scale), "height": int(bh / scale),
            "area_percent": round(area_percent, 3),
            "contrast": round(contrast, 1),
            "direction": direction,
            "circularity": round(circularity, 3),
            "extent": round(extent, 3),
        })
    regions.sort(key=lambda r: r["contrast"] * r["area_percent"] ** 0.5, reverse=True)
    regions = regions[:MAX_REGIONS]
    for number, r in enumerate(regions, start=1):
        r["number"] = number

    overlay = original.copy()
    thick = max(2, int(round(max(oh, ow) / 600)))
    for r in regions:
        p1, p2 = (r["x"], r["y"]), (r["x"] + r["width"], r["y"] + r["height"])
        cv2.rectangle(overlay, p1, p2, (0, 215, 255), thick)
        cv2.putText(overlay, str(r["number"]), (p1[0], max(p1[1] - 6, 20 * thick)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6 * thick, (0, 215, 255), thick, cv2.LINE_AA)
    ok, png = cv2.imencode(".png", overlay)
    if not ok:
        raise ValueError("Could not create overlay image.")

    return {
        "method": "image processing (local lightness contrast in both polarities, not AI)",
        "note": "Candidate regions only. They can be scratches, chips, reflections, edges or dirt. An inspector must decide.",
        "image_width": ow, "image_height": oh,
        "region_count": len(regions),
        "suppressed_count": len(suppressed),
        "regions": regions,
        "suppressed_regions": suppressed,
        "overlay_png": png.tobytes(),
    }
