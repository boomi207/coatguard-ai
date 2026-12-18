

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import streamlit as st
from PIL import Image, ImageEnhance

from frontend import api_client


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
UPLOADS_DIR = PROJECT_ROOT / "uploads"

DEFECT_CLASSES = [
    "Clean (No Defect)",
    "Surface Scratches",
    "Paint Chips",
    "Surface Scuffs",
    "Mixed Surface Defects",
]

PAGES = [
    ("Dashboard", "📊"),
    ("Image Upload", "📤"),
    ("Inspection & Findings", "🔍"),
    ("Human Review", "✅"),
    ("Inspection History", "🗂️"),
]

NO_AI_TEXT = "Not available — AI model is not connected."


def ensure_sample_assets() -> dict[str, Path]:
    """Create the uploads folder without generating sample/demo images."""
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    return {}


class InspectionRecord(dict):
    """A UI record whose image is downloaded only when requested."""

    def get(self, key, default=None):  # noqa: A003
        if key == "image_bytes":
            return self._image_bytes() or default
        return super().get(key, default)

    def __getitem__(self, key):
        if key == "image_bytes":
            return self._image_bytes()
        return super().__getitem__(key)

    def _image_bytes(self) -> bytes | None:
        cache = st.session_state.setdefault("_image_cache", {})
        name = super().get("image_filename")

        if not name:
            return None

        if name not in cache:
            try:
                cache[name] = api_client.get_image_bytes(name)
            except api_client.ApiError:
                return None

        return cache[name]


def to_ui_record(row: dict[str, Any]) -> InspectionRecord:
    """Convert a database row into the dictionary used by UI pages."""

    ai_prediction = row.get("ai_prediction")
    correction = row.get("human_correction")
    decision = row.get("inspector_decision") or "Pending Review"

    if correction:
        final_class = correction
    elif ai_prediction and decision != "Rejected":
        final_class = ai_prediction
    else:
        final_class = None

    if final_class is None:
        defect_status = "Pending Review"
    elif final_class == "Clean (No Defect)":
        defect_status = "Clean"
    else:
        defect_status = "Defects Detected"

    confidence = row.get("ai_confidence")

    return InspectionRecord(
        inspection_id=row["inspection_id"],
        inspection_date=(row.get("upload_date") or "")[:16],
        component_id=row.get("component_id", ""),
        component_name=row.get("component_name") or "Component",
        file_name=(
            row.get("original_filename")
            or row.get("image_filename", "")
        ),
        image_filename=row.get("image_filename", ""),
        defect_status=defect_status,
        defect_classification=final_class or "Not reviewed",
        ai_prediction=ai_prediction,
        ai_suggestion=ai_prediction or NO_AI_TEXT,
        ai_confidence=(
            round(confidence * 100, 1)
            if confidence is not None
            else 0.0
        ),
        inspector_decision=decision,
        human_correction=correction,
        reviewed_by=row.get("inspector_name") or "—",
        inspector_notes=row.get("inspector_notes") or "",
        reviewed_at=row.get("reviewed_at") or "",
        inspection_status=row.get(
            "inspection_status",
            "Pending Review",
        ),
        findings=[],
    )


def refresh_history() -> None:
    """Reload inspection records from the backend database."""

    try:
        rows = api_client.list_inspections(limit=200)

    except api_client.ApiError as error:
        st.session_state["backend_error"] = str(error)
        st.session_state["inspection_history"] = []
        return

    st.session_state["backend_error"] = None

    records = [to_ui_record(row) for row in rows]

    st.session_state["inspection_history"] = records

    active = st.session_state.get("active_inspection")

    if active:
        fresh = next(
            (
                record
                for record in records
                if record["inspection_id"]
                == active.get("inspection_id")
            ),
            None,
        )

        st.session_state["active_inspection"] = fresh


def get_analysis(
    inspection_id: str,
    force: bool = False,
) -> dict | None:
    """Get analysis for one inspection and cache it in this session."""

    cache = st.session_state.setdefault("_analysis_cache", {})

    if force or inspection_id not in cache:
        try:
            result = api_client.analyze_inspection(inspection_id)

            result["overlay_png"] = api_client.get_overlay_bytes(
                inspection_id
            )

        except api_client.ApiError as error:
            cache[inspection_id] = {
                "error": str(error)
            }
            return cache[inspection_id]

        cache[inspection_id] = result

    return cache[inspection_id]


def init_session_state() -> None:
    """Initialize UI state. Inspection records live in the database."""

    defaults = {
        "current_page": "Dashboard",
        "inspection_history": [],
        "uploaded_image_bytes": None,
        "uploaded_file_meta": None,
        "active_inspection": None,
        "last_review_confirmation": None,
        "backend_error": None,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    ensure_sample_assets()


def navigate_to(page_name: str) -> None:
    """Set the active frontend page in session state."""

    st.session_state["current_page"] = page_name


def create_inspection_from_upload(
    image_bytes: bytes,
    file_meta: dict[str, Any],
) -> InspectionRecord:
    """Upload an image and create a real backend inspection record."""

    filename = file_meta.get(
        "name",
        "uploaded_component.png",
    )

    stored = api_client.upload_image(
        filename,
        image_bytes,
    )

    row = api_client.create_inspection(
        image_filename=stored["filename"],
        component_id=file_meta.get("component_id", ""),
        component_name=file_meta.get("component_name", ""),
        original_filename=(
            stored.get("original_filename") or filename
        ),
    )

    record = to_ui_record(row)

    # Run backend analysis, if an analysis model/service is available.
    get_analysis(
        row["inspection_id"],
        force=True,
    )

    st.session_state.setdefault(
        "_image_cache",
        {},
    )[stored["filename"]] = image_bytes

    st.session_state["uploaded_image_bytes"] = image_bytes
    st.session_state["last_review_confirmation"] = None

    refresh_history()

    st.session_state["active_inspection"] = next(
        (
            item
            for item in st.session_state["inspection_history"]
            if item["inspection_id"] == record["inspection_id"]
        ),
        record,
    )

    return st.session_state["active_inspection"]


def build_processed_preview_placeholder(
    image_bytes: bytes,
    findings: list[dict[str, Any]] | None = None,
) -> Image.Image:
    """Return a neutral preview without fake defect overlays."""

    image = Image.open(
        io.BytesIO(image_bytes)
    ).convert("RGB")

    return ImageEnhance.Contrast(image).enhance(1.05)


def build_segmentation_preview_placeholder(
    image_bytes: bytes,
) -> Image.Image:
    """Return the original uploaded image without a fake mask."""

    return Image.open(
        io.BytesIO(image_bytes)
    ).convert("RGB")


def compute_dashboard_metrics() -> dict[str, Any]:
    """Calculate dashboard totals from database records."""

    records = st.session_state.get(
        "inspection_history",
        [],
    )

    total = len(records)

    defects = sum(
        1
        for record in records
        if record.get("defect_status") == "Defects Detected"
    )

    clean = sum(
        1
        for record in records
        if record.get("defect_status") == "Clean"
    )

    pending = sum(
        1
        for record in records
        if record.get("inspector_decision") == "Pending Review"
    )

    return {
        "total": total,
        "defects": defects,
        "clean": clean,
        "pending": pending,
    }
