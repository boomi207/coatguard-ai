"""Small helper that lets the Streamlit pages talk to the FastAPI backend.

Every function returns REAL data from the backend, or raises ApiError.
Nothing here invents data.
"""

from __future__ import annotations

import os
from typing import Any

import requests

API_URL = os.environ.get("COATGUARD_API_URL", "http://127.0.0.1:8000").rstrip("/")
SHORT_TIMEOUT = 10
UPLOAD_TIMEOUT = 60


class ApiError(Exception):
    """Raised when the backend cannot be reached or returns an error."""


def _request(method: str, path: str, timeout: int = SHORT_TIMEOUT, **kwargs: Any) -> requests.Response:
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=timeout, **kwargs)
    except requests.exceptions.ConnectionError as error:
        raise ApiError(
            "Cannot reach the backend. Start it with: "
            "python -m uvicorn backend.main:app --reload"
        ) from error
    except requests.exceptions.Timeout as error:
        raise ApiError("The backend took too long to respond.") from error
    except requests.exceptions.RequestException as error:
        raise ApiError(f"Request failed: {error}") from error

    if not response.ok:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        if isinstance(detail, list):  # FastAPI validation errors
            detail = "; ".join(str(item.get("msg", item)) for item in detail)
        raise ApiError(str(detail))
    return response


def backend_is_online() -> bool:
    try:
        return _request("GET", "/health", timeout=3).json().get("status") == "healthy"
    except (ApiError, ValueError):
        return False


def upload_image(filename: str, content: bytes) -> dict:
    """Send an image to the backend. Returns the stored filename and details."""
    return _request(
        "POST", "/upload", timeout=UPLOAD_TIMEOUT, files={"file": (filename, content)}
    ).json()


def create_inspection(
    image_filename: str,
    component_id: str = "",
    component_name: str = "",
    original_filename: str = "",
) -> dict:
    return _request(
        "POST",
        "/inspections",
        json={
            "image_filename": image_filename,
            "component_id": component_id,
            "component_name": component_name,
            "original_filename": original_filename,
        },
    ).json()


def list_inspections(
    search: str = "", status: str = "", decision: str = "", defect: str = "", limit: int = 200
) -> list[dict]:
    params = {"search": search, "status": status, "decision": decision, "defect": defect, "limit": limit}
    return _request("GET", "/inspections", params=params).json()["inspections"]


def get_inspection(inspection_id: str) -> dict:
    return _request("GET", f"/inspections/{inspection_id}").json()


def get_stats() -> dict:
    return _request("GET", "/inspections/stats").json()


def save_review(
    inspection_id: str,
    decision: str,
    inspector_name: str,
    human_correction: str | None = None,
    inspector_notes: str = "",
) -> dict:
    return _request(
        "PUT",
        f"/inspections/{inspection_id}/review",
        json={
            "decision": decision,
            "inspector_name": inspector_name,
            "human_correction": human_correction,
            "inspector_notes": inspector_notes,
        },
    ).json()


def get_image_bytes(image_filename: str) -> bytes:
    return _request("GET", f"/uploads/{image_filename}", timeout=UPLOAD_TIMEOUT).content
def model_status() -> dict:
    return _request("GET", "/model/status", timeout=UPLOAD_TIMEOUT).json()


def analyze_inspection(inspection_id: str) -> dict:
    """Run the model (if one exists) and the candidate-region finder."""
    return _request("POST", f"/inspections/{inspection_id}/analyze", timeout=UPLOAD_TIMEOUT).json()


def get_overlay_bytes(inspection_id: str) -> bytes:
    return _request("GET", f"/inspections/{inspection_id}/overlay", timeout=UPLOAD_TIMEOUT).content
