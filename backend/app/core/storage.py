import os
import shutil
import uuid
from pathlib import Path
from typing import Optional

from fastapi import UploadFile
from app.core.config import settings


UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads" / "employees"
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def ensure_upload_dir() -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    return UPLOAD_DIR


def save_profile_photo(
    employee_id: int,
    file: UploadFile,
) -> str:
    """Save an employee profile photo securely and return a relative URL path."""
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise ValueError("Invalid image format. Only JPEG, PNG, and WebP are allowed.")

    contents = file.file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise ValueError("Image must be under 5 MB.")

    ensure_upload_dir()

    file_extension = Path(file.filename or "").suffix.lower()
    safe_filename = f"emp_{employee_id}_{uuid.uuid4().hex}{file_extension}"
    file_path = UPLOAD_DIR / safe_filename

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(
            __import__("io").BytesIO(contents), buffer
        )

    return f"/uploads/employees/{safe_filename}"


def delete_profile_photo(photo_url: Optional[str]) -> None:
    """Delete a profile photo file if it exists."""
    if not photo_url:
        return
    try:
        file_path = Path(__file__).resolve().parents[2] / photo_url.lstrip("/")
        if file_path.exists():
            file_path.unlink()
    except Exception:
        pass


def get_photo_path(photo_url: Optional[str]) -> Optional[Path]:
    """Resolve a photo URL to an absolute filesystem path."""
    if not photo_url:
        return None
    path = Path(__file__).resolve().parents[2] / photo_url.lstrip("/")
    return path if path.exists() else None
