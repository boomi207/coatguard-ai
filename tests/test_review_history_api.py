"""CGA-012 review history API tests. Requires isolated backend and COATGUARD_TEST_DB."""
import io
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
test_db = os.environ.get("COATGUARD_TEST_DB")
if not test_db:
    sys.exit("Set COATGUARD_TEST_DB to the isolated backend database path.")
os.environ["COATGUARD_DB"] = test_db

import requests as http  # noqa: E402
from PIL import Image  # noqa: E402
from _auth import client as admin  # noqa: E402
from backend import database as db  # noqa: E402

BASE = os.environ.get("COATGUARD_API_BASE", "http://127.0.0.1:8000")
results = []


def check(name, condition, extra=""):
    results.append(bool(condition))
    print(("PASS  " if condition else "FAIL  ") + name + (f"  -> {extra}" if not condition else ""))


admin_me = admin.get(f"{BASE}/auth/me").json()["user"]
admin_id = admin_me["id"]

inspector_email = "inspector-cga012@example.com"
inspector_password = "inspector-cga012-password"
created = admin.post(
    f"{BASE}/auth/inspectors",
    json={"display_name": "Inspector User", "email": inspector_email, "password": inspector_password},
)
check("create inspector for review history test", created.status_code == 201, created.text)
inspector = http.Session()
login = inspector.post(f"{BASE}/auth/login", json={"email": inspector_email, "password": inspector_password})
check("inspector login", login.status_code == 200, login.text)
inspector_me = inspector.get(f"{BASE}/auth/me").json()["user"]
inspector_id = inspector_me["id"]

buf = io.BytesIO()
Image.new("RGB", (80, 60), (30, 80, 160)).save(buf, "PNG")
up = admin.post(f"{BASE}/upload", files={"file": ("history.png", buf.getvalue(), "image/png")})
img = up.json().get("filename", "")
created_insp = admin.post(f"{BASE}/inspections", json={"image_filename": img, "component_id": "CGA012-API", "original_filename": "history.png"})
check("create inspection", created_insp.status_code == 201, created_insp.text)
iid = created_insp.json().get("inspection_id", "")

anon = http.Session()
r = anon.put(f"{BASE}/inspections/{iid}/review", json={"decision": "Accepted", "inspector_notes": "anon"})
check("anonymous review rejected", r.status_code == 401, r.text)

r = admin.put(
    f"{BASE}/inspections/{iid}/review",
    json={
        "decision": "Accepted",
        "human_correction": None,
        "inspector_notes": "admin note",
        "inspector_name": "Impostor Admin",
        "reviewer_user_id": 999999,
        "reviewed_by": 999999,
    },
)
check("admin review saved", r.status_code == 200, r.text)
history = db.list_review_history(iid)
check("admin history records admin user id", len(history) == 1 and history[0]["reviewer_user_id"] == admin_id and history[0]["legacy"] == 0, history)
check("history uses session display name", history and history[0]["reviewer_name"] == admin_me["display_name"], history)
check("history timestamp server generated", history and bool(history[0]["reviewed_at"]))
record = admin.get(f"{BASE}/inspections/{iid}").json()
check("client-supplied identity ignored", record["inspector_name"] == admin_me["display_name"] and record["inspector_decision"] == "Accepted", record)
first_snapshot = dict(history[0])

r = inspector.put(
    f"{BASE}/inspections/{iid}/review",
    json={
        "decision": "Rejected",
        "human_correction": None,
        "inspector_notes": "inspector note",
        "inspector_name": "Admin",
        "reviewer_user_id": admin_id,
    },
)
check("inspector review saved", r.status_code == 200, r.text)
history = db.list_review_history(iid)
check("second review creates second history record", len(history) == 2, history)
check("first history record unchanged", history[0] == first_snapshot, history)
check("inspector history records inspector user id", history[1]["reviewer_user_id"] == inspector_id and history[1]["reviewer_name"] == inspector_me["display_name"] and history[1]["decision"] == "Rejected", history[1])

r = admin.put(f"{BASE}/inspections/{iid}/review", json={"decision": "Accepted", "human_correction": "Paint Chips", "inspector_notes": "bad"})
check("CGA-010 still rejects correction for accepted", r.status_code == 400, r.text)
check("failed review does not add history", len(db.list_review_history(iid)) == 2)

check("inspector cannot list inspectors", inspector.get(f"{BASE}/auth/inspectors").status_code == 403)
check("admin can list inspectors", admin.get(f"{BASE}/auth/inspectors").status_code == 200)

admin.delete(f"{BASE}/inspections/{iid}")
admin.delete(f"{BASE}/uploads/{img}")

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
