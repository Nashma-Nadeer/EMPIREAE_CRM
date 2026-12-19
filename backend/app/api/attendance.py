import logging

from fastapi import APIRouter, Depends, HTTPException
import base64
import numpy as np
from sqlalchemy.orm import Session

logger = logging.getLogger("app.attendance")

from app.database.database import get_db
from app.models.employee import Employee
from app.models.company_location import CompanyLocation
from app.models.attendance import AttendanceRecord
from app.models.employee_face_profile import EmployeeFaceProfile

from app.schemas.attendance import (
    AttendanceRequest,
    FaceAttendanceRequest,
    CompanyLocationCreate,
    CompanyLocationResponse
)

from app.auth.dependencies import (
    get_current_employee,
    require_permission
)

from app.modules.attendance.attendance_service import (
    check_in,
    check_out
)

from app.modules.attendance.face_service import face_service
from app.core.biometric_security import decrypt_embedding


router = APIRouter(
    prefix="/attendance",
    tags=["Attendance Management"]
)


@router.post("/locations", response_model=CompanyLocationResponse)
def create_company_location(
    data: CompanyLocationCreate,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("attendance.manage")
    )
):

    existing = db.query(CompanyLocation).filter(
        CompanyLocation.is_active == True
    ).first()

    if existing:
        raise HTTPException(
            400,
            "An active company location already exists."
        )

    location = CompanyLocation(**data.model_dump())

    db.add(location)
    db.commit()
    db.refresh(location)

    return location


@router.get("/locations", response_model=list[CompanyLocationResponse])
def list_company_locations(
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("attendance.manage")
    )
):

    return db.query(CompanyLocation).all()


def _decode_base64_image(data: str) -> bytes:
    """Decode a base64-encoded image (with optional data: URI prefix)."""
    if data.startswith("data:"):
        _, _, b64 = data.partition(",")
    else:
        b64 = data
    return base64.b64decode(b64)


def _verify_employee_face(db: Session, employee: Employee, image_bytes: bytes) -> dict:
    """Verify a live captured face against the employee's active template.

    Also applies the configured (experimental) liveness check to the live
    frame. Returns face verification result plus liveness status.
    """
    profile = db.query(EmployeeFaceProfile).filter(
        EmployeeFaceProfile.employee_id == employee.id,
        EmployeeFaceProfile.is_active == True,
    ).first()

    if not profile:
        raise HTTPException(404, "Face profile not registered for this employee.")

    registered_bytes = decrypt_embedding(profile.face_embedding)
    registered_embedding = np.frombuffer(registered_bytes, dtype=np.float32)

    face_result = face_service.verify_frame(image_bytes, registered_embedding)

    # Diagnostic only: logs employee id, detection/match result and similarity, never
    # the image or the embedding.
    logger.info(
        "Face verify: employee_id=%s detected=%s reason=%s matched=%s similarity=%s size=%s",
        employee.employee_id,
        face_result.get("detected"), face_result.get("reason"),
        face_result.get("matched"), face_result.get("similarity"),
        face_result.get("face_relative_size"),
    )

    # Apply the configured liveness check to the live frame. This is the
    # experimental single-frame heuristic; it is reported but the caller
    # decides whether it blocks. It is never trusted from a client token.
    liveness_result = face_service.detect_liveness(image_bytes)
    logger.info(
        "Liveness check: employee_id=%s is_live=%s status=%s",
        employee.employee_id,
        liveness_result.get("is_live"),
        liveness_result.get("liveness_status"),
    )

    face_result["liveness"] = liveness_result
    return face_result


@router.post("/check-in")
def employee_check_in(
    data: FaceAttendanceRequest,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        get_current_employee
    )
):

    if not any(
        role.is_active and (
            role.name == "Super Admin" or
            any(p.name == "attendance.check_in" for p in role.permissions)
        )
        for role in current_employee.roles
    ):
        raise HTTPException(403, "Check-in permission required.")

    face_verified = False
    face_similarity = None
    liveness_verified = False

    if data.face_image:
        image_bytes = _decode_base64_image(data.face_image)
        face_result = _verify_employee_face(db, current_employee, image_bytes)
        face_verified = bool(face_result.get("matched"))
        face_similarity = face_result.get("similarity")

        liveness = face_result.get("liveness") or {}
        liveness_verified = bool(liveness.get("is_live"))
    else:
        # face_image is required by the schema; GPS-only is not permitted.
        face_verified = False

    if data.face_image and not face_result.get("detected"):
        reason = face_result.get("reason")
        messages = {
            "no_face": "No face detected. Check-in denied.",
            "face_too_small": "Face too far from camera. Check-in denied.",
            "poor_lighting": "Poor lighting. Check-in denied.",
            "blurry": "Image too blurry. Check-in denied.",
            "multiple_faces": "Multiple faces detected. Check-in denied.",
            "poor_quality": "Poor image quality. Check-in denied.",
        }
        raise HTTPException(400, messages.get(reason, "Face could not be detected. Check-in denied."))

    if data.face_image and not face_verified:
        raise HTTPException(403, "Face does not match the registered employee. Check-in denied.")

    return check_in(
        db,
        current_employee.id,
        data.latitude,
        data.longitude,
        data.location_accuracy,
        face_verified=face_verified,
        liveness_verified=liveness_verified,
        verification_method="face_recognition" if face_verified else "gps",
        face_similarity=face_similarity,
    )


@router.post("/check-out")
def employee_check_out(
    data: FaceAttendanceRequest,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        get_current_employee
    )
):

    if not any(
        role.is_active and (
            role.name == "Super Admin" or
            any(p.name == "attendance.check_out" for p in role.permissions)
        )
        for role in current_employee.roles
    ):
        raise HTTPException(403, "Check-out permission required.")

    face_verified = False
    face_similarity = None
    liveness_verified = False

    if data.face_image:
        image_bytes = _decode_base64_image(data.face_image)
        face_result = _verify_employee_face(db, current_employee, image_bytes)
        face_verified = bool(face_result.get("matched"))
        face_similarity = face_result.get("similarity")

        liveness = face_result.get("liveness") or {}
        liveness_verified = bool(liveness.get("is_live"))
    else:
        face_verified = False

    if data.face_image and not face_result.get("detected"):
        reason = face_result.get("reason")
        messages = {
            "no_face": "No face detected. Check-out denied.",
            "face_too_small": "Face too far from camera. Check-out denied.",
            "poor_lighting": "Poor lighting. Check-out denied.",
            "blurry": "Image too blurry. Check-out denied.",
            "multiple_faces": "Multiple faces detected. Check-out denied.",
            "poor_quality": "Poor image quality. Check-out denied.",
        }
        raise HTTPException(400, messages.get(reason, "Face could not be detected. Check-out denied."))

    if data.face_image and not face_verified:
        raise HTTPException(403, "Face does not match the registered employee. Check-out denied.")

    return check_out(
        db,
        current_employee.id,
        data.latitude,
        data.longitude,
        data.location_accuracy,
        face_verified=face_verified,
        liveness_verified=liveness_verified,
        verification_method="face_recognition" if face_verified else "gps",
        face_similarity=face_similarity,
    )


@router.get("/my-attendance")
def my_attendance(
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        get_current_employee
    )
):

    return db.query(AttendanceRecord).filter(
        AttendanceRecord.employee_id == current_employee.id
    ).order_by(
        AttendanceRecord.attendance_date.desc()
    ).all()


@router.get("/all")
def all_attendance(
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("attendance.view_all")
    )
):

    return db.query(AttendanceRecord).order_by(
        AttendanceRecord.attendance_date.desc()
    ).all()