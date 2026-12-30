"""Synthetic image-processing regression checks.

Run from the project folder:  python tests/test_image_processing.py
Uses temporary storage only; no server or real database is touched.
"""
import io
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["COATGUARD_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from backend import main as backend_main  # noqa: E402
from backend.highlight import find_candidate_regions  # noqa: E402

results = []


def check(name, condition, extra=""):
    results.append(bool(condition))
    print(("PASS  " if condition else "FAIL  ") + name + (f"  -> {extra}" if not condition else ""))


def image_bytes(img, fmt="PNG"):
    buf = io.BytesIO()
    img.save(buf, fmt)
    return buf.getvalue()


def solid(color, size=(300, 500)):
    return Image.fromarray(np.full((size[0], size[1], 3), color, dtype=np.uint8))


def regions_for(img):
    return find_candidate_regions(image_bytes(img))


def box_overlaps(box, x1, y1, x2, y2):
    return box["x"] < x2 and box["x"] + box["width"] > x1 and box["y"] < y2 and box["y"] + box["height"] > y1


# Dark scratches must be candidates in both light and dark paint.
light = solid(210)
ImageDraw.Draw(light).line([(100, 150), (400, 160)], fill=(20, 20, 20), width=5)
found = regions_for(light)
check("dark scratch on light panel is detected", found["region_count"] >= 1 and any(r.get("direction") == "darker" for r in found["regions"]), found["region_count"])
check("dark scratch box overlaps the mark", any(box_overlaps(r, 100, 148, 400, 162) for r in found["regions"]), found["regions"][:2])

dark_panel = Image.fromarray(np.tile(np.array([30, 60, 160], dtype=np.uint8), (300, 500, 1)))
ImageDraw.Draw(dark_panel).line([(100, 150), (400, 160)], fill=(0, 0, 0), width=5)
found = regions_for(dark_panel)
check("dark scratch on dark panel is detected", found["region_count"] >= 1, found["region_count"])

# Bright/whitish scratches must keep working.
bright = solid(180)
ImageDraw.Draw(bright).line([(100, 150), (400, 160)], fill=(245, 245, 245), width=5)
found = regions_for(bright)
check("bright scratch on light panel is still detected", found["region_count"] >= 1 and any(r.get("direction") == "brighter" for r in found["regions"]), found["region_count"])

# Bolt-hole-like circles are suppressed and reported separately, not hidden silently.
dark_holes = solid(210)
d = ImageDraw.Draw(dark_holes)
for x, y in [(80, 80), (250, 80), (420, 80), (80, 220), (250, 220), (420, 220)]:
    d.ellipse((x - 12, y - 12, x + 12, y + 12), fill=(30, 30, 30))
found = regions_for(dark_holes)
check("dark bolt holes are not candidate defects", found["region_count"] == 0 and found["suppressed_count"] >= 6, (found["region_count"], found["suppressed_count"]))

pale_holes = Image.fromarray(np.tile(np.array([30, 60, 160], dtype=np.uint8), (300, 500, 1)))
d = ImageDraw.Draw(pale_holes)
for x, y in [(80, 80), (250, 80), (420, 80), (80, 220), (250, 220), (420, 220)]:
    d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=(230, 230, 230))
found = regions_for(pale_holes)
check("pale bolt highlights on dark panel are suppressed", found["region_count"] == 0 and found["suppressed_count"] >= 6, (found["region_count"], found["suppressed_count"]))

ring_holes = Image.fromarray(np.tile(np.array([30, 60, 160], dtype=np.uint8), (300, 500, 1)))
d = ImageDraw.Draw(ring_holes)
for x, y in [(80, 80), (250, 80), (420, 80), (80, 220), (250, 220), (420, 220)]:
    d.ellipse((x - 12, y - 12, x + 12, y + 12), fill=(220, 220, 220))
    d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=(0, 0, 0))
found = regions_for(ring_holes)
check("ringed bolt holes are suppressed", found["region_count"] == 0 and found["suppressed_count"] >= 6, (found["region_count"], found["suppressed_count"]))

# An irregular chip must not be suppressed by the fastener heuristic.
chip = solid(210)
ImageDraw.Draw(chip).polygon([(300, 120), (360, 110), (385, 150), (370, 200), (320, 205), (295, 160)], fill=(120, 80, 40))
found = regions_for(chip)
check("irregular chip is still detected", found["region_count"] >= 1, found["region_count"])

# EXIF orientation: analysis, overlay, and reported dimensions use the displayed orientation.
exif_image = Image.new("RGB", (40, 20), (30, 60, 160))
exif = Image.Exif()
exif[274] = 6
buf = io.BytesIO()
exif_image.save(buf, "JPEG", exif=exif)
jpeg_bytes = buf.getvalue()

details = backend_main._read_image_details(jpeg_bytes)
check("upload details use oriented dimensions", details["width"] == 20 and details["height"] == 40, details)
normalized = backend_main._normalize_orientation(jpeg_bytes, "JPEG")
with Image.open(io.BytesIO(normalized)) as stored:
    check("stored rotated JPEG is normalized", stored.size == (20, 40) and stored.getexif().get(274) in (None, 1), (stored.size, stored.getexif().get(274)))
plain_jpeg = image_bytes(Image.new("RGB", (40, 20), (30, 60, 160)), "JPEG")
check("orientation-1 JPEG is not re-encoded", backend_main._normalize_orientation(plain_jpeg, "JPEG") == plain_jpeg)

found = find_candidate_regions(jpeg_bytes)
check("candidate regions use oriented dimensions", found["image_width"] == 20 and found["image_height"] == 40, (found["image_width"], found["image_height"]))
with Image.open(io.BytesIO(found["overlay_png"])) as overlay:
    check("overlay PNG matches oriented dimensions", overlay.size == (20, 40), overlay.size)

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
