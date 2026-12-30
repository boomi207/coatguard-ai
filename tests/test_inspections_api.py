
"""Inspection API test. Run while the backend is running:  python tests/test_inspections_api.py
It deletes the test records it creates."""
import io
import os
import sys

from _auth import client as requests
from PIL import Image

BASE = os.environ.get("COATGUARD_API_BASE", "http://127.0.0.1:8000")
results = []


def check(name, condition, extra=""):
    results.append(bool(condition))
    print(("PASS  " if condition else "FAIL  ") + name + (f"  -> {extra}" if not condition else ""))


buf = io.BytesIO()
Image.new("RGB", (80, 60), (20, 50, 150)).save(buf, "PNG")
up = requests.post(f"{BASE}/upload", files={"file": ("t.png", buf.getvalue(), "image/png")})
img = up.json()["filename"]

r = requests.get(f"{BASE}/classes")
check("GET /classes has 5 classes", r.ok and len(r.json()["defect_classes"]) == 5, r.text)

r = requests.post(f"{BASE}/inspections", json={"image_filename": "nothere.png"})
check("create with missing image -> 404", r.status_code == 404, r.text)
r = requests.post(f"{BASE}/inspections", json={"image_filename": "../main.py"})
check("create with bad filename -> 404", r.status_code == 404, r.text)

r = requests.post(f"{BASE}/inspections", json={"image_filename": img, "component_id": "TEST-DOOR", "original_filename": "t.png"})
check("create inspection", r.status_code == 201, r.text)
rec = r.json() if r.ok else {}
iid = rec.get("inspection_id", "")
check("new record is Pending Review", rec.get("inspection_status") == "Pending Review")
check("no fake AI prediction", rec.get("ai_prediction") is None and rec.get("ai_confidence") is None)

r = requests.get(f"{BASE}/inspections/{iid}"); check("get one", r.ok and r.json()["component_id"] == "TEST-DOOR")
r = requests.get(f"{BASE}/inspections/INSP-NOPE"); check("get missing -> 404", r.status_code == 404)
r = requests.get(f"{BASE}/inspections", params={"search": "TEST-DOOR"})
check("search finds it", r.ok and any(x["inspection_id"] == iid for x in r.json()["inspections"]))
r = requests.get(f"{BASE}/inspections", params={"status": "Pending Review"})
check("filter by status", r.ok and any(x["inspection_id"] == iid for x in r.json()["inspections"]))

r = requests.put(f"{BASE}/inspections/{iid}/review", json={"decision": "Corrected", "inspector_name": "Tester"})
check("corrected without class -> 400", r.status_code == 400, r.text)
r = requests.put(f"{BASE}/inspections/{iid}/review", json={"decision": "Maybe", "inspector_name": "Tester"})
check("bad decision -> 400", r.status_code == 400, r.text)
r = requests.put(f"{BASE}/inspections/{iid}/review", json={"decision": "Corrected", "inspector_name": "Tester", "human_correction": "Not A Class"})
check("corrected invalid class -> 400", r.status_code == 400, r.text)
before_correction = requests.get(f"{BASE}/inspections/{iid}").json()
for decision in ("Accepted", "Rejected"):
    r = requests.put(f"{BASE}/inspections/{iid}/review", json={"decision": decision, "inspector_name": "Tester", "human_correction": "Paint Chips"})
    check(f"{decision.lower()} with correction -> 400", r.status_code == 400, r.text)
check("rejected correction reviews do not modify record", requests.get(f"{BASE}/inspections/{iid}").json() == before_correction)
r = requests.put(f"{BASE}/inspections/{iid}/review", json={"decision": "Corrected", "inspector_name": "Tester", "human_correction": "Paint Chips", "inspector_notes": "api test"})
check("save review", r.ok and r.json()["inspector_decision"] == "Corrected" and r.json()["human_correction"] == "Paint Chips", r.text)
check("review marks Reviewed", r.ok and r.json()["inspection_status"] == "Reviewed")
r = requests.put(f"{BASE}/inspections/INSP-NOPE/review", json={"decision": "Accepted", "inspector_name": "T"})
check("review missing -> 404", r.status_code == 404)

r = requests.get(f"{BASE}/inspections/stats"); check("stats", r.ok and r.json()["total"] >= 1 and r.json()["corrected"] >= 1, r.text)

r = requests.delete(f"{BASE}/inspections/{iid}"); check("delete inspection", r.ok, r.text)
r = requests.get(f"{BASE}/inspections/{iid}"); check("deleted -> 404", r.status_code == 404)
requests.delete(f"{BASE}/uploads/{img}")

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
