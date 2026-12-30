"""CGA-012 review history database tests. Uses a temporary database only."""
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["COATGUARD_DB"] = str(Path(tempfile.mkdtemp()) / "review_history.db")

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
    except Exception as e:
        return f"wrong error: {e!r}"
    return "no error raised"


LEGACY_SCHEMA = """
CREATE TABLE inspections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inspection_id TEXT NOT NULL UNIQUE,
    component_id TEXT NOT NULL,
    component_name TEXT NOT NULL DEFAULT '',
    image_filename TEXT NOT NULL,
    original_filename TEXT NOT NULL DEFAULT '',
    upload_date TEXT NOT NULL,
    ai_prediction TEXT,
    ai_confidence REAL,
    ai_model_version TEXT,
    inspector_decision TEXT NOT NULL DEFAULT 'Pending Review',
    human_correction TEXT,
    inspector_name TEXT NOT NULL DEFAULT '',
    inspector_notes TEXT NOT NULL DEFAULT '',
    reviewed_at TEXT,
    inspection_status TEXT NOT NULL DEFAULT 'Pending Review'
);
"""

# Build a pre-history database fixture, then migrate it with init_db().
legacy_path = Path(os.environ["COATGUARD_DB"])
conn = sqlite3.connect(legacy_path)
conn.executescript(LEGACY_SCHEMA)
conn.execute(
    """
    INSERT INTO inspections (
        inspection_id, component_id, component_name, image_filename, original_filename,
        upload_date, inspector_decision, human_correction, inspector_name, inspector_notes,
        reviewed_at, inspection_status
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
    ("INSP-LEGACY-0001", "LEGACY-1", "Legacy part", "legacy.jpg", "legacy.jpg", "2020-01-01 00:00:00", "Accepted", None, "Legacy Inspector", "old note", "2020-01-01 00:00:01", "Reviewed"),
)
conn.execute(
    """
    INSERT INTO inspections (
        inspection_id, component_id, component_name, image_filename, original_filename,
        upload_date, inspector_decision, human_correction, inspector_name, inspector_notes,
        reviewed_at, inspection_status
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
    ("INSP-LEGACY-0002", "LEGACY-2", "Pending part", "pending.jpg", "pending.jpg", "2020-01-02 00:00:00", "Pending Review", None, "", "", None, "Pending Review"),
)
conn.commit()
conn.close()

db.init_db()
db.init_db()

legacy = db.get_inspection("INSP-LEGACY-0001")
pending = db.get_inspection("INSP-LEGACY-0002")
check("migration preserves legacy inspection", legacy["inspector_name"] == "Legacy Inspector" and legacy["inspector_decision"] == "Accepted" and legacy["inspector_notes"] == "old note")
check("migration preserves pending inspection", pending["inspection_status"] == "Pending Review")
legacy_history = db.list_review_history("INSP-LEGACY-0001")
check("legacy review backfilled once", len(legacy_history) == 1, legacy_history)
check("legacy identity marked unknown", legacy_history and legacy_history[0]["legacy"] == 1 and legacy_history[0]["reviewer_user_id"] is None and legacy_history[0]["reviewer_name"] == "Legacy Inspector")
check("pending inspection has no history", db.list_review_history("INSP-LEGACY-0002") == [])

record = db.create_inspection("new.jpg", component_id="CGA012-1")
iid = record["inspection_id"]
first = db.save_review(iid, "Accepted", "Inspector One", None, "first note", reviewer_user_id=42)
check("review saved with authenticated user id", first["inspector_decision"] == "Accepted" and first["inspector_name"] == "Inspector One")
history = db.list_review_history(iid)
check("history records reviewer user id", len(history) == 1 and history[0]["reviewer_user_id"] == 42 and history[0]["legacy"] == 0 and history[0]["reviewer_name"] == "Inspector One")
check("history timestamp is server generated", bool(history and history[0]["reviewed_at"]))
snapshot = dict(history[0])

second = db.save_review(iid, "Rejected", "Inspector Two", None, "second note", reviewer_user_id=43)
check("second review creates second history record", len(db.list_review_history(iid)) == 2)
check("first history record remains unchanged", db.list_review_history(iid)[0] == snapshot)
check("latest inspection reflects second review", second["inspector_decision"] == "Rejected" and second["inspector_name"] == "Inspector Two")

check("CGA-010 still rejects correction for accepted", raises(ValueError, db.save_review, iid, "Accepted", "Inspector Two", "Paint Chips") is True)
check("failed review does not add history", len(db.list_review_history(iid)) == 2)

# Atomicity: force the history insert to fail and verify the inspection update rolls back.
fail_path = Path(os.environ["COATGUARD_DB"])
conn = sqlite3.connect(fail_path)
conn.execute("DROP TRIGGER IF EXISTS fail_review_history")
conn.execute("CREATE TRIGGER fail_review_history BEFORE INSERT ON inspection_reviews BEGIN SELECT RAISE(ABORT, 'history failed'); END")
conn.commit()
conn.close()
atomic = db.create_inspection("atomic.jpg", component_id="CGA012-ATOMIC")
atomic_id = atomic["inspection_id"]
try:
    db.save_review(atomic_id, "Accepted", "Inspector One", None, "atomic note", reviewer_user_id=42)
    atomic_error = "no error raised"
except Exception as exc:
    atomic_error = exc
check("failed history insert raises", atomic_error != "no error raised", atomic_error)
check("inspection update rolled back", db.get_inspection(atomic_id)["inspection_status"] == "Pending Review" and db.get_inspection(atomic_id)["inspector_decision"] == "Pending Review")
check("no partial history row", db.list_review_history(atomic_id) == [])
conn = sqlite3.connect(fail_path)
conn.execute("DROP TRIGGER IF EXISTS fail_review_history")
conn.commit()
conn.close()
recovered = db.save_review(atomic_id, "Accepted", "Inspector One", None, "atomic note", reviewer_user_id=42)
check("review succeeds after trigger removed", recovered["inspection_status"] == "Reviewed" and len(db.list_review_history(atomic_id)) == 1)

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
