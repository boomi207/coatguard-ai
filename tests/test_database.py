"""Database test. Uses a temporary database, so your real data is not touched.
Run from the project folder:  python tests/test_database.py"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["COATGUARD_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")

from backend import database as db  # noqa: E402

results = []


def check(name, condition, extra=""):
    results.append(bool(condition))
    print(("PASS  " if condition else "FAIL  ") + name + (f"  -> {extra}" if not condition else ""))


def raises(exc, fn, *a, **k):
    try:
        fn(*a, **k)
    except exc:
        return True
    except Exception as e:  # wrong exception type
        return f"wrong error: {e!r}"
    return "no error raised"


db.init_db()
db.init_db()
check("init_db can run twice", True)

a = db.create_inspection("a1.jpg", component_id="DOOR-1", original_filename="door.png")
b = db.create_inspection("b2.png", component_name="Bumper")
check("inspection ids are sequential", a["inspection_id"].endswith("-0001") and b["inspection_id"].endswith("-0002"), (a["inspection_id"], b["inspection_id"]))
check("auto component id is created", b["component_id"].startswith("CMP-"))
check("new record is Pending Review", a["inspection_status"] == "Pending Review" and a["inspector_decision"] == "Pending Review")
check("no AI prediction is invented", a["ai_prediction"] is None and a["ai_confidence"] is None)

ai = db.create_inspection("c3.png", ai_prediction="Paint Chips", ai_confidence=0.81, ai_model_version="test")
check("AI prediction stored when provided", ai["ai_prediction"] == "Paint Chips" and ai["ai_confidence"] == 0.81)
check("bad AI class rejected", raises(ValueError, db.create_inspection, "x.png", ai_prediction="Banana") is True)
check("bad confidence rejected", raises(ValueError, db.create_inspection, "x.png", ai_confidence=1.7) is True)

r = db.save_review(ai["inspection_id"], "Corrected", "Boomika", "Surface Scratches", "looks like scratches")
check("review saved", r["inspector_decision"] == "Corrected" and r["human_correction"] == "Surface Scratches" and r["inspection_status"] == "Reviewed")
check("AI prediction NOT overwritten by review", r["ai_prediction"] == "Paint Chips" and r["ai_confidence"] == 0.81)
check("corrected needs valid class", raises(ValueError, db.save_review, a["inspection_id"], "Corrected", "X", None) is True)
check("corrected invalid class rejected", raises(ValueError, db.save_review, ai["inspection_id"], "Corrected", "Boomika", "Not A Class") is True)
check("inspector name required", raises(ValueError, db.save_review, a["inspection_id"], "Accepted", "  ") is True)
check("bad decision rejected", raises(ValueError, db.save_review, a["inspection_id"], "Maybe", "X") is True)
check("unknown inspection -> LookupError", raises(LookupError, db.save_review, "INSP-NOPE", "Accepted", "X") is True)
pending_before = db.get_inspection(a["inspection_id"])
check("accepted with correction rejected", raises(ValueError, db.save_review, a["inspection_id"], "Accepted", "Boomika", "Paint Chips") is True)
check("rejected with correction rejected", raises(ValueError, db.save_review, a["inspection_id"], "Rejected", "Boomika", "Paint Chips") is True)
check("non-corrected invalid correction rejected", raises(ValueError, db.save_review, a["inspection_id"], "Accepted", "Boomika", "Not A Class") is True)
check("rejected correction reviews do not modify record", db.get_inspection(a["inspection_id"]) == pending_before)
null_review = db.save_review(a["inspection_id"], "Accepted", "Boomika", None)
check("accepted with null correction allowed", null_review["inspector_decision"] == "Accepted" and null_review["human_correction"] is None)
db.save_review(a["inspection_id"], "Accepted", "Boomika")

check("search by component", [x["component_id"] for x in db.list_inspections(search="DOOR")] == ["DOOR-1"])
check("filter by decision", len(db.list_inspections(decision="Corrected")) == 1)
check("filter by status", len(db.list_inspections(status="Pending Review")) == 1)
check("filter by defect (AI or human)", len(db.list_inspections(defect="Surface Scratches")) == 1)
check("search with quote chars is safe (no SQL injection)", db.list_inspections(search="'; DROP TABLE inspections;--") == [] and len(db.list_inspections()) == 3)
check("newest first", db.list_inspections()[0]["inspection_id"] == ai["inspection_id"])

s = db.get_stats()
check("stats are correct", s == {"total": 3, "pending": 1, "reviewed": 2, "accepted": 1, "rejected": 0, "corrected": 1}, s)
check("delete works", db.delete_inspection(b["inspection_id"]) and db.get_inspection(b["inspection_id"]) is None)
check("delete missing returns False", db.delete_inspection("INSP-NOPE") is False)

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
