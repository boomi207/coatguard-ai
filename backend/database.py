
"""SQLite storage for CoatGuard AI inspections.

Important design rule:
AI prediction and human inspector decision are stored separately.
A human review never overwrites the AI prediction.
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "coatguard.db"

DEFECT_CLASSES = [
    "Clean (No Defect)",
    "Surface Scratches",
    "Paint Chips",
    "Surface Scuffs",
    "Mixed Surface Defects",
]

DECISIONS = ["Accepted", "Rejected", "Corrected"]

PENDING = "Pending Review"
STATUSES = [PENDING, "Reviewed"]


SCHEMA = """
CREATE TABLE IF NOT EXISTS inspections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inspection_id TEXT NOT NULL UNIQUE,
    component_id TEXT NOT NULL,
    component_name TEXT NOT NULL DEFAULT '',
    image_filename TEXT NOT NULL,
    original_filename TEXT NOT NULL DEFAULT '',
    upload_date TEXT NOT NULL,

    -- AI prediction
    ai_prediction TEXT,
    ai_confidence REAL,
    ai_model_version TEXT,

    -- Human inspector review
    inspector_decision TEXT NOT NULL DEFAULT 'Pending Review',
    human_correction TEXT,
    inspector_name TEXT NOT NULL DEFAULT '',
    inspector_notes TEXT NOT NULL DEFAULT '',
    reviewed_at TEXT,
    inspection_status TEXT NOT NULL DEFAULT 'Pending Review'
);

CREATE TABLE IF NOT EXISTS inspection_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inspection_id TEXT NOT NULL,
    reviewer_user_id INTEGER,
    reviewer_name TEXT NOT NULL DEFAULT '',
    decision TEXT NOT NULL,
    human_correction TEXT,
    inspector_notes TEXT NOT NULL DEFAULT '',
    reviewed_at TEXT NOT NULL,
    legacy INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS inspection_counters (
    day TEXT PRIMARY KEY,
    next_seq INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_insp_date
ON inspections(upload_date);

CREATE INDEX IF NOT EXISTS idx_insp_status
ON inspections(inspection_status);
"""


def _db_path() -> Path:
    """Return the configured database path."""
    return Path(os.environ.get("COATGUARD_DB", DEFAULT_DB_PATH))


@contextmanager
def get_conn():
    """Create and manage a SQLite database connection."""
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create database tables and indexes."""
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _backfill_inspection_counters(conn)
        _backfill_legacy_reviews(conn)


def _backfill_inspection_counters(conn: sqlite3.Connection) -> None:
    """Seed per-day ID counters from existing inspection IDs without lowering them."""
    best: dict[str, int] = {}
    for row in conn.execute("SELECT inspection_id FROM inspections"):
        inspection_id = row["inspection_id"]
        if not inspection_id.startswith("INSP-") or len(inspection_id) <= 14:
            continue
        day = inspection_id[5:13]
        suffix = inspection_id[14:]
        if len(day) == 8 and day.isdigit() and suffix.isdigit():
            best[day] = max(best.get(day, 0), int(suffix))
    for day, seq in best.items():
        conn.execute(
            """
            INSERT INTO inspection_counters (day, next_seq)
            VALUES (?, ?)
            ON CONFLICT(day) DO UPDATE SET next_seq = MAX(next_seq, excluded.next_seq)
            """,
            (day, seq),
        )


def _backfill_legacy_reviews(conn: sqlite3.Connection) -> None:
    """Preserve pre-history reviews as legacy rows with unknown user identity."""
    conn.execute(
        """
        INSERT INTO inspection_reviews (
            inspection_id,
            reviewer_user_id,
            reviewer_name,
            decision,
            human_correction,
            inspector_notes,
            reviewed_at,
            legacy
        )
        SELECT
            inspection_id,
            NULL,
            inspector_name,
            inspector_decision,
            human_correction,
            inspector_notes,
            COALESCE(reviewed_at, ?),
            1
        FROM inspections
        WHERE inspection_status = 'Reviewed'
          AND inspection_id NOT IN (SELECT inspection_id FROM inspection_reviews)
        """,
        (_now(),),
    )


def _now() -> str:
    """Return current date and time."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def create_inspection(
    image_filename: str,
    component_id: str = "",
    component_name: str = "",
    original_filename: str = "",
    ai_prediction: str | None = None,
    ai_confidence: float | None = None,
    ai_model_version: str | None = None,
) -> dict:
    """Create a new inspection record."""

    if ai_prediction is not None and ai_prediction not in DEFECT_CLASSES:
        raise ValueError(f"Unknown defect class: {ai_prediction}")

    if ai_confidence is not None and not 0.0 <= ai_confidence <= 1.0:
        raise ValueError("ai_confidence must be between 0 and 1.")

    today = datetime.now().strftime("%Y%m%d")
    prefix = f"INSP-{today}-"

    with get_conn() as conn:
        # Allocate and insert atomically so concurrent creates cannot reuse an ID.
        conn.execute("BEGIN IMMEDIATE")
        seq_row = conn.execute(
            """
            INSERT INTO inspection_counters (day, next_seq)
            VALUES (?, 1)
            ON CONFLICT(day) DO UPDATE SET next_seq = next_seq + 1
            RETURNING next_seq
            """,
            (today,),
        ).fetchone()
        seq = int(seq_row["next_seq"]) if seq_row else 1

        inspection_id = f"{prefix}{seq:04d}"

        component_id = (
            component_id.strip()
            or f"CMP-{today}-{seq:04d}"
        )

        conn.execute(
            """
            INSERT INTO inspections (
                inspection_id,
                component_id,
                component_name,
                image_filename,
                original_filename,
                upload_date,
                ai_prediction,
                ai_confidence,
                ai_model_version
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                inspection_id,
                component_id,
                component_name.strip(),
                image_filename,
                original_filename,
                _now(),
                ai_prediction,
                ai_confidence,
                ai_model_version,
            ),
        )

    return get_inspection(inspection_id)


def get_inspection(inspection_id: str) -> dict | None:
    """Get one inspection by ID."""

    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT *
            FROM inspections
            WHERE inspection_id = ?
            """,
            (inspection_id,),
        ).fetchone()

    return dict(row) if row else None


def list_inspections(
    search: str = "",
    status: str = "",
    decision: str = "",
    defect: str = "",
    limit: int = 100,
    offset: int = 0,
) -> list[dict]:
    """Search and filter inspection history."""

    where = []
    params = []

    if search.strip():
        like = f"%{search.strip()}%"

        where.append(
            """
            (
                inspection_id LIKE ?
                OR component_id LIKE ?
                OR component_name LIKE ?
                OR image_filename LIKE ?
                OR original_filename LIKE ?
                OR inspector_notes LIKE ?
            )
            """
        )

        params += [like] * 6

    if status:
        where.append("inspection_status = ?")
        params.append(status)

    if decision:
        where.append("inspector_decision = ?")
        params.append(decision)

    if defect:
        where.append(
            "(ai_prediction = ? OR human_correction = ?)"
        )
        params += [defect, defect]

    sql = "SELECT * FROM inspections"

    if where:
        sql += " WHERE " + " AND ".join(where)

    sql += " ORDER BY id DESC LIMIT ? OFFSET ?"

    params += [
        max(1, min(limit, 500)),
        max(0, offset),
    ]

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()

    return [dict(row) for row in rows]


def save_review(
    inspection_id: str,
    decision: str,
    inspector_name: str,
    human_correction: str | None = None,
    inspector_notes: str = "",
    reviewer_user_id: int | None = None,
) -> dict:
    """Save human review without changing AI prediction."""

    if decision not in DECISIONS:
        raise ValueError(
            f"Decision must be one of {DECISIONS}."
        )

    if not inspector_name.strip():
        raise ValueError("Inspector name is required.")

    if decision == "Corrected":
        if human_correction not in DEFECT_CLASSES:
            raise ValueError(
                "A corrected review needs a valid defect class."
            )

    elif human_correction is not None:
        raise ValueError(
            "human_correction is only allowed when decision is Corrected."
        )

    reviewed_at = _now()
    with get_conn() as conn:
        cur = conn.execute(
            """
            UPDATE inspections
            SET
                inspector_decision = ?,
                human_correction = ?,
                inspector_name = ?,
                inspector_notes = ?,
                reviewed_at = ?,
                inspection_status = 'Reviewed'
            WHERE inspection_id = ?
            """,
            (
                decision,
                human_correction,
                inspector_name.strip(),
                inspector_notes.strip(),
                reviewed_at,
                inspection_id,
            ),
        )

        if cur.rowcount == 0:
            raise LookupError("Inspection not found.")

        conn.execute(
            """
            INSERT INTO inspection_reviews (
                inspection_id,
                reviewer_user_id,
                reviewer_name,
                decision,
                human_correction,
                inspector_notes,
                reviewed_at,
                legacy
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                inspection_id,
                reviewer_user_id,
                inspector_name.strip(),
                decision,
                human_correction,
                inspector_notes.strip(),
                reviewed_at,
                1 if reviewer_user_id is None else 0,
            ),
        )

    return get_inspection(inspection_id)


def list_review_history(inspection_id: str) -> list[dict]:
    """Return immutable review history for an inspection, oldest first."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM inspection_reviews
            WHERE inspection_id = ?
            ORDER BY id
            """,
            (inspection_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def set_ai_result(
    inspection_id: str,
    prediction: str,
    confidence: float,
    model_version: str,
) -> dict:
    """Save AI prediction separately from human review."""

    if prediction not in DEFECT_CLASSES:
        raise ValueError(
            f"Unknown defect class: {prediction}"
        )

    if not 0.0 <= confidence <= 1.0:
        raise ValueError(
            "confidence must be between 0 and 1."
        )

    with get_conn() as conn:
        cur = conn.execute(
            """
            UPDATE inspections
            SET
                ai_prediction = ?,
                ai_confidence = ?,
                ai_model_version = ?
            WHERE inspection_id = ?
            """,
            (
                prediction,
                confidence,
                model_version,
                inspection_id,
            ),
        )

        if cur.rowcount == 0:
            raise LookupError("Inspection not found.")

    return get_inspection(inspection_id)


def delete_inspection(inspection_id: str) -> bool:
    """Delete an inspection record."""

    with get_conn() as conn:
        cur = conn.execute(
            """
            DELETE FROM inspections
            WHERE inspection_id = ?
            """,
            (inspection_id,),
        )

    return cur.rowcount > 0


def image_has_inspection(image_filename: str) -> bool:
    """Return True when an inspection already references this image filename."""
    with get_conn() as conn:
        return conn.execute(
            "SELECT 1 FROM inspections WHERE image_filename = ? LIMIT 1",
            (image_filename,),
        ).fetchone() is not None


def get_stats() -> dict:
    """Return dashboard statistics based on inspector decisions."""

    with get_conn() as conn:

        def count(query: str) -> int:
            return conn.execute(query).fetchone()[0]

        return {
            "total": count(
                "SELECT COUNT(*) FROM inspections"
            ),
            "pending": count(
                """
                SELECT COUNT(*) FROM inspections
                WHERE inspection_status = 'Pending Review'
                """
            ),
            "reviewed": count(
                """
                SELECT COUNT(*) FROM inspections
                WHERE inspection_status = 'Reviewed'
                """
            ),
            "accepted": count(
                """
                SELECT COUNT(*) FROM inspections
                WHERE inspector_decision = 'Accepted'
                """
            ),
            "rejected": count(
                """
                SELECT COUNT(*) FROM inspections
                WHERE inspector_decision = 'Rejected'
                """
            ),
            "corrected": count(
                """
                SELECT COUNT(*) FROM inspections
                WHERE inspector_decision = 'Corrected'
                """
            ),
        }
