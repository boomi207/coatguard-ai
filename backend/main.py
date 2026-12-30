import os
import re
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from backend.inspections import register_upload as register_pending_upload, router as inspections_router
from backend.auth import get_current_user, router as auth_router
from backend import database as db


app = FastAPI(
    title="CoatGuard AI API",
    description="Painted Component Quality Inspection Backend",
    version="1.1.0",
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
UPLOAD_DIR = Path(os.environ.get("COATGUARD_UPLOAD_DIR", PROJECT_ROOT / "uploads"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
FORMAT_TO_EXTENSION = {"JPEG": ".jpg", "PNG": ".png"}
MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_PIXELS = 50_000_000

SAFE_NAME = re.compile(r"^[0-9a-f]{32}\.(jpg|jpeg|png)$")
SIGNED_IN = [Depends(get_current_user)]


def _get_existing_image(filename: str) -> Path:
    """Return the path of a stored image or raise 404."""
    name = Path(filename).name
    file_path = UPLOAD_DIR / name
    if not SAFE_NAME.match(name) or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Image not found.")
    return file_path


def _read_image_details(content: bytes) -> dict:
    """Validate uploaded image content and return its displayed dimensions."""
    try:
        with Image.open(BytesIO(content)) as probe:
            image_format = probe.format
            probe.verify()
        with Image.open(BytesIO(content)) as image:
            oriented = ImageOps.exif_transpose(image)
            width, height = oriented.size
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
    ):
        raise HTTPException(
            status_code=400,
            detail="File is not a valid image. Please upload a real JPG or PNG.",
        )

    if image_format not in FORMAT_TO_EXTENSION:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, JPEG and PNG images are allowed.",
        )

    if width * height > MAX_PIXELS:
        raise HTTPException(
            status_code=413,
            detail="Image resolution is too large.",
        )

    return {
        "format": image_format,
        "width": width,
        "height": height,
    }


def _normalize_orientation(content: bytes, image_format: str) -> bytes:
    """Bake EXIF orientation into the stored image when it is needed."""
    try:
        with Image.open(BytesIO(content)) as image:
            if image.getexif().get(274) in (None, 1):
                return content
            oriented = ImageOps.exif_transpose(image)
            buffer = BytesIO()
            if image_format == "JPEG":
                oriented.convert("RGB").save(buffer, format="JPEG", quality=95)
            else:
                oriented.save(buffer, format="PNG", optimize=True)
            return buffer.getvalue()
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail="File is not a valid image. Please upload a real JPG or PNG.",
        ) from error


@app.get("/")
def home():
    return {
        "message": "Welcome to CoatGuard AI Backend",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.post("/upload", dependencies=SIGNED_IN)
async def upload_image(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    original_name = file.filename or ""
    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, JPEG and PNG images are allowed.",
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Image size must be 10 MB or less.",
        )

    details = _read_image_details(content)
    content = _normalize_orientation(content, details["format"])

    safe_extension = FORMAT_TO_EXTENSION[details["format"]]
    safe_filename = f"{uuid4().hex}{safe_extension}"
    (UPLOAD_DIR / safe_filename).write_bytes(content)
    register_pending_upload(safe_filename, user["id"])

    return {
        "message": "Image uploaded successfully",
        "filename": safe_filename,
        "original_filename": Path(original_name).name,
        "size_bytes": len(content),
        "width": details["width"],
        "height": details["height"],
        "format": details["format"],
        "status": "success",
    }


@app.get("/uploads", dependencies=SIGNED_IN)
def list_uploaded_images():
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    files = sorted(
        f.name
        for f in UPLOAD_DIR.iterdir()
        if f.is_file() and SAFE_NAME.match(f.name)
    )

    return {
        "total_images": len(files),
        "files": files,
    }


@app.get("/uploads/{filename}/info", dependencies=SIGNED_IN)
def get_image_info(filename: str):
    file_path = _get_existing_image(filename)

    info = {
        "filename": file_path.name,
        "size_bytes": file_path.stat().st_size,
        "file_type": file_path.suffix.lower(),
        "status": "success",
    }

    try:
        with Image.open(file_path) as img:
            oriented = ImageOps.exif_transpose(img)
            info.update({
                "width": oriented.width,
                "height": oriented.height,
                "format": img.format,
            })
    except (UnidentifiedImageError, OSError):
        raise HTTPException(
            status_code=500,
            detail="Stored image is unreadable.",
        )

    return info


@app.get("/uploads/{filename}", dependencies=SIGNED_IN)
def view_uploaded_image(filename: str):
    return FileResponse(_get_existing_image(filename))


@app.delete("/uploads/{filename}", dependencies=SIGNED_IN)
def delete_uploaded_image(filename: str):
    file_path = _get_existing_image(filename)
    with db.get_conn() as conn:
        used = conn.execute(
            "SELECT 1 FROM inspections WHERE image_filename = ?", (file_path.name,)
        ).fetchone()
    if used:
        raise HTTPException(status_code=409, detail="Image belongs to an inspection record.")
    file_path.unlink()

    return {
        "message": "Image deleted successfully",
        "filename": file_path.name,
        "status": "success",
    }


app.include_router(inspections_router)
app.include_router(auth_router)