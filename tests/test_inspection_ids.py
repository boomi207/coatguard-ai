import os
import sqlite3
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

_tmp = tempfile.mkdtemp(prefix="coatguard-cga009-")
os.environ["COATGUARD_DB"] = os.path.join(_tmp, "test.db")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import database as db

PASS = FAIL = 0


def check(name, cond):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"PASS: {name}")
    else:
        FAIL += 1
        print(f"FAIL: {name}")


def suffix(insp_id):
    return int(insp_id.rsplit("-", 1)[1])


def main():
    db.init_db()
    today = datetime.now().strftime("%Y%m%d")
    prefix = f"INSP-{today}-"

    a = db.create_inspection("a.png")
    b = db.create_inspection("b.png")
    check("first IDs sequential", suffix(a["inspection_id"]) == 1 and suffix(b["inspection_id"]) == 2)

    db.delete_inspection(a["inspection_id"])
    c = db.create_inspection("c.png")
    check("deleted ID is not reused", suffix(c["inspection_id"]) == 3)
    check("new ID still unique", c["inspection_id"] not in {a["inspection_id"], b["inspection_id"]})

    with db.get_conn() as conn:
        conn.execute(
            "INSERT INTO inspection_counters(day,next_seq) VALUES(?,?) "
            "ON CONFLICT(day) DO UPDATE SET next_seq=excluded.next_seq",
            (today, 9999),
        )
    d = db.create_inspection("d.png")
    e = db.create_inspection("e.png")
    check("supports sequence above 9999", suffix(d["inspection_id"]) == 10000 and suffix(e["inspection_id"]) == 10001)
    check("five-digit IDs are unique", d["inspection_id"] != e["inspection_id"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(lambda i: db.create_inspection(f"t{i}.png"), range(8)))
    ids = [r["inspection_id"] for r in rows]
    check("concurrent creates produce unique IDs", len(set(ids)) == 8)
    check("concurrent IDs are sequential after counter", sorted(suffix(i) for i in ids) == list(range(10002, 10010)))

    # Review history stays attached to the old immutable ID, not a reused one.
    hist_target = db.create_inspection("hist.png")
    db.save_review(hist_target["inspection_id"], "Accepted", "Reviewer", reviewer_user_id=1)
    db.delete_inspection(hist_target["inspection_id"])
    after = db.create_inspection("after.png")
    check("history is not attached to a later ID", db.list_review_history(after["inspection_id"]) == [])
    check("old history row remains for old ID", len(db.list_review_history(hist_target["inspection_id"])) == 1)

    # A failed insert rolls back the counter allocation with the inspection row.
    with db.get_conn() as conn:
        conn.execute(
            "CREATE TRIGGER fail_inspection_insert BEFORE INSERT ON inspections "
            "BEGIN SELECT RAISE(ABORT, 'forced failure'); END"
        )
    failed = False
    try:
        db.create_inspection("fail.png")
    except sqlite3.Error:
        failed = True
    with db.get_conn() as conn:
        conn.execute("DROP TRIGGER IF EXISTS fail_inspection_insert")
    recovered = db.create_inspection("recover.png")
    check("failed transaction leaves no partial inspection", failed and recovered["inspection_id"].startswith(prefix))
    with db.get_conn() as conn:
        check("only committed inspections exist", conn.execute("SELECT COUNT(*) c FROM inspections WHERE image_filename='fail.png'").fetchone()["c"] == 0)

    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
