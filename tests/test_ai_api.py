"""AI / analysis API test. Run while the backend is running:  python tests/test_ai_api.py
Works whether or not a trained model exists, and deletes the records it creates."""
import io
import os
import sys

import numpy as np
from _auth import client as requests
from PIL import Image, ImageDraw

BASE = os.environ.get("COATGUARD_API_BASE", "http://127.0.0.1:8000")
results = []


def check(name, condition, extra=""):
    results.append(bool(condition))
    print(("PASS  " if condition else "FAIL  ") + name + (f"  -> {extra}" if not condition else ""))


def png(img):
    b = io.BytesIO(); img.save(b, "PNG"); return b.getvalue()


def new_inspection(image_bytes, cid):
    up = requests.post(f"{BASE}/upload", files={"file": ("t.png", image_bytes)}).json()["filename"]
    rec = requests.post(f"{BASE}/inspections", json={"image_filename": up, "component_id": cid}).json()
    return up, rec["inspection_id"]


rng = np.random.default_rng(3)
base = (rng.normal(40, 3, (400, 600, 3)).clip(0, 255) + np.array([0, 20, 90])).clip(0, 255).astype("uint8")
plain = Image.fromarray(base)
marked = plain.copy()
ImageDraw.Draw(marked).line([(150, 200), (330, 215)], fill=(235, 235, 235), width=6)   # a bright scratch

status = requests.get(f"{BASE}/model/status").json()
has_model = status.get("available") is True
check("GET /model/status answers", "available" in status, status)
print(f"      (model available: {has_model})")

f1, id1 = new_inspection(png(marked), "AI-MARKED")
f2, id2 = new_inspection(png(plain), "AI-PLAIN")

r = requests.post(f"{BASE}/inspections/{id1}/analyze")
check("analyze works", r.ok, r.text[:200])
a = r.json() if r.ok else {}
regions = a.get("candidate_regions", {})
check("candidate regions are labelled as not-AI", "not AI" in regions.get("method", ""))
check("marked image: scratch found as a candidate", regions.get("region_count", 0) >= 1, regions.get("region_count"))
box = (regions.get("regions") or [{}])[0]
check("candidate box is on the scratch", box and box.get("x", 999) < 330 and box.get("x", 0) + box.get("width", 0) > 150 and box.get("y", 999) < 225 and box.get("y", 0) + box.get("height", 0) > 190, box)

r2 = requests.post(f"{BASE}/inspections/{id2}/analyze").json()
check("plain panel: no candidate regions", r2["candidate_regions"]["region_count"] == 0, r2["candidate_regions"]["region_count"])

rec = requests.get(f"{BASE}/inspections/{id1}").json()
if has_model:
    check("model ran: prediction stored in AI columns", rec["ai_prediction"] and 0 <= rec["ai_confidence"] <= 1, rec)
    check("prediction is a known class", a["prediction"]["prediction"] in status["classes"])
    check("probabilities sum to ~1", abs(sum(a["prediction"]["probabilities"].values()) - 1) < 0.01)
else:
    check("no model: NO prediction invented", a.get("prediction") is None and rec["ai_prediction"] is None and rec["ai_confidence"] is None, rec)

rv = requests.put(f"{BASE}/inspections/{id1}/review", json={"decision": "Corrected", "inspector_name": "T", "human_correction": "Surface Scratches"}).json()
requests.post(f"{BASE}/inspections/{id1}/analyze")
after = requests.get(f"{BASE}/inspections/{id1}").json()
check("re-analysis never touches the human review", after["human_correction"] == "Surface Scratches" and after["inspector_decision"] == "Corrected" and after["inspector_name"] == "Tester", after)

o = requests.get(f"{BASE}/inspections/{id1}/overlay")
check("overlay is a PNG image", o.ok and o.headers["content-type"] == "image/png" and o.content[:4] == b"\x89PNG")
check("overlay of missing inspection -> 404", requests.get(f"{BASE}/inspections/INSP-NOPE/overlay").status_code == 404)
check("analyze missing inspection -> 404", requests.post(f"{BASE}/inspections/INSP-NOPE/analyze").status_code == 404)

for iid, f in ((id1, f1), (id2, f2)):
    requests.delete(f"{BASE}/inspections/{iid}"); requests.delete(f"{BASE}/uploads/{f}")
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)