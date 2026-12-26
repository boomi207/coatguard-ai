"""Candidate defect regions found with classic image processing (OpenCV).

IMPORTANT: this is NOT an AI result. It only marks places where the colour or
brightness differs strongly from the paint around it. A mark can be a scratch,
a chip, a reflection, a panel edge or dirt. An inspector must decide.
"""

from __future__ import annotations

import cv2
import numpy as np

MAX_SIDE = 1024        # work on a reduced copy so it is fast and size-independent
MAX_REGIONS = 8
MAX_AREA_PERCENT = 2.0       # a 'defect' covering more of the picture than this is an edge, shadow or reflection
MIN_AREA_FRACTION = 0.00004   # ignore specks smaller than this share of the image


def find_candidate_regions(image_bytes: bytes) -> dict:
    """Return candidate regions (boxes in ORIGINAL image pixels) and an overlay PNG."""
    data = np.frombuffer(image_bytes, dtype=np.uint8)
    original = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if original is None:
        raise ValueError("Image could not be decoded.")

    oh, ow = original.shape[:2]
    scale = min(1.0, MAX_SIDE / max(oh, ow))
    small = cv2.resize(original, (max(1, int(ow * scale)), max(1, int(oh * scale))), interpolation=cv2.INTER_AREA) if scale < 1 else original
    h, w = small.shape[:2]

    # Scratches and chips on dark / coloured paint show up as marks that are
    # BRIGHTER than the paint around them and less colourful (whitish or bare metal).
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
    pale = hsv[..., 1] < 110                                # not strongly coloured
    mask = ((brighter > threshold) & pale).astype(np.uint8) * 255
    deviation = brighter

    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    min_area = MIN_AREA_FRACTION * h * w
    regions = []
    for c in contours:
        area = cv2.contourArea(c)
        if area < min_area or 100.0 * area / (h * w) > MAX_AREA_PERCENT:
            continue
        x, y, bw, bh = cv2.boundingRect(c)
        strength = float(deviation[y:y + bh, x:x + bw][mask[y:y + bh, x:x + bw] > 0].mean())
        regions.append({
            "x": int(x / scale), "y": int(y / scale),
            "width": int(bw / scale), "height": int(bh / scale),
            "area_percent": round(100.0 * area / (h * w), 3),
            "contrast": round(strength, 1),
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
        "method": "image processing (bright, pale marks against the local paint), not AI",
        "note": "Candidate regions only. They can be scratches, chips, reflections, edges or dirt. An inspector must decide.",
        "image_width": ow, "image_height": oh,
        "region_count": len(regions),
        "regions": regions,
        "overlay_png": png.tobytes(),
    }