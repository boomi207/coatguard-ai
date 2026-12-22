
"""Inspection records API (database + human review).

This router is added to the main app with two lines at the end of main.py.
"""

import re
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from backend.auth import get_current_user

from backend import database as db
from backend import highlight, inference

PROJECT_ROOT = Path(__file__).resolve().parent.parent
UPLOAD_DIR = PROJECT_ROOT / "uploads"
SAFE_NAME = re.compile(r"^[0-9a-f]{32}\.(jpg|jpeg|png)$")

router = APIRouter(
    tags=["inspections"],
    dependencies=[Depends(get_current_user)],
)
db.init_db()


class NewInspection(BaseModel):
    image_filename: str = Field(..., description="Filename returned by POST /upload")
    component_id: str = Field("", max_length=60)
    component_name: str = Field("", max_length=120)
    original_filename: str = Field("", max_length=255)


class ReviewIn(BaseModel):
    decision: str = Field(..., description="Accepted, Rejected or Corrected")
    inspector_name: str = Field(..., max_length=80)
    human_correction: str | None = Field(None, description="Required when decision is Corrected")
    inspector_notes: str = Field("", max_length=2000)


@router.get("/classes")
def defect_classes():
    return {"defect_classes": db.DEFECT_CLASSES, "decisions": db.DECISIONS}


@router.post("/inspections", status_code=201)
def create_inspection(body: NewInspection):
    name = Path(body.image_filename).name
    if not SAFE_NAME.match(name) or not (UPLOAD_DIR / name).is_file():
        raise HTTPException(status_code=404, detail="Image not found. Upload it first.")
    # No AI model is connected yet, so no prediction is stored (never invented).
    return db.create_inspection(
        image_filename=name,
        component_id=body.component_id,
        component_name=body.component_name,
        original_filename=body.original_filename,
    )


@router.get("/inspections")
def list_inspections(
    search: str = "",
    status: str = "",
    decision: str = "",
    defect: str = "",
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    items = db.list_inspections(search, status, decision, defect, limit, offset)
    return {"count": len(items), "inspections": items}


@router.get("/inspections/stats")
def inspection_stats():
    return db.get_stats()


@router.get("/inspections/{inspection_id}")
def get_inspection(inspection_id: str):
    record = db.get_inspection(inspection_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    return record


@router.put("/inspections/{inspection_id}/review")
def review_inspection(inspection_id: str, body: ReviewIn):
    try:
        return db.save_review(
            inspection_id,
            body.decision,
            body.inspector_name,
            body.human_correction,
            body.inspector_notes,
        )
    except LookupError:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.delete("/inspections/{inspection_id}")
def delete_inspection(inspection_id: str):
    # Deletes the record only. The image file stays in uploads/.
    if not db.delete_inspection(inspection_id):
        raise HTTPException(status_code=404, detail="Inspection not found.")
    return {"message": "Inspection deleted", "inspection_id": inspection_id, "status": "success"}

# --- AI analysis ---------------------------------------------------------

def _read_inspection_image(inspection_id: str) -> tuple[dict, bytes]:
    record = db.get_inspection(inspection_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    path = UPLOAD_DIR / record["image_filename"]
    if not SAFE_NAME.match(path.name) or not path.is_file():
        raise HTTPException(status_code=404, detail="The image file for this inspection is missing.")
    return record, path.read_bytes()


@router.get("/model/status")
def model_status():
    return inference.model_status()


@router.post("/inspections/{inspection_id}/analyze")
def analyze_inspection(inspection_id: str):
    """Run the trained model (if there is one) and the candidate-region finder.

    The model result is stored in the AI columns. Candidate regions are
    image-processing hints, not AI, and are not stored.
    """
    record, image_bytes = _read_inspection_image(inspection_id)

    try:
        found = highlight.find_candidate_regions(image_bytes)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    regions = {k: v for k, v in found.items() if k != "overlay_png"}

    prediction = None
    try:
        prediction = inference.predict(image_bytes)
        record = db.set_ai_result(
            inspection_id,
            prediction["prediction"],
            prediction["confidence"],
            prediction["model_version"],
        )
    except inference.ModelNotAvailable:
        pass  # honest default: no model, no prediction

    return {
        "inspection": record,
        "model": inference.model_status(),
        "prediction": prediction,
        "candidate_regions": regions,
    }


@router.get("/inspections/{inspection_id}/overlay")
def inspection_overlay(inspection_id: str):
    """PNG of the image with numbered candidate-region boxes."""
    _, image_bytes = _read_inspection_image(inspection_id)
    try:
        found = highlight.find_candidate_regions(image_bytes)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    return Response(content=found["overlay_png"], media_type="image/png")