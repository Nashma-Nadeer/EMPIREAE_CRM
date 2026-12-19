import logging

import numpy as np

logger = logging.getLogger("app.face")

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile
)

from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.employee import Employee
from app.models.employee_face_profile import EmployeeFaceProfile

from app.auth.dependencies import (
    get_current_employee,
    require_permission
)

from app.modules.attendance.face_service import face_service

from app.core.biometric_security import (
    encrypt_embedding,
    decrypt_embedding
)


router = APIRouter(
    prefix="/face",
    tags=["Face Recognition"]
)


# --------------------------------
# EMPLOYEE SELF-ENROLLMENT REMOVED
# --------------------------------
# Webcam/employee self-enrollment (/face/register/me) has been removed by
# policy. Face registration is HR/Admin-only via photo upload at
# /face/register/{employee_id}. This route shadows the dynamic
# /face/register/{employee_id} path for "me" and returns 404 so self
# enrollment is explicitly unavailable to employees.

@router.post("/register/me")
async def register_my_face_removed():
    raise HTTPException(
        404,
        "Employee self-enrollment via webcam is disabled. "
        "HR/Admin must register your face using a photo upload."
    )


# --------------------------------
# ADMIN REGISTER EMPLOYEE FACE (PHOTO UPLOAD)
# --------------------------------

@router.post("/register/{employee_id}")
async def register_employee_face(
    employee_id: int,
    consent: bool = Form(...),
    image: UploadFile = File(...),
    request: Request = None,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("attendance.manage")
    )
):
    from app.core.audit import write_audit_log

    if not consent:
        raise HTTPException(400, "Employee biometric consent is required.")

    employee = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.is_active == True
    ).first()

    if not employee:
        raise HTTPException(404, "Active employee not found.")

    if image.content_type not in [
        "image/jpeg",
        "image/png",
        "image/webp"
    ]:
        raise HTTPException(400, "Invalid image format.")

    image_bytes = await image.read()

    if not image_bytes or len(image_bytes) > 5 * 1024 * 1024:
        raise HTTPException(400, "Image must be under 5 MB.")

    # Duplicate check runs before any image processing: fail fast and do not
    # accept a new photograph for an employee who already has a profile.
    existing = db.query(EmployeeFaceProfile).filter(
        EmployeeFaceProfile.employee_id == employee_id
    ).first()

    if existing:
        raise HTTPException(
            409,
            "Face profile already exists. Use /face/replace/{employee_id} to replace."
        )

    try:
        # Generates the embedding only after detecting EXACTLY one face;
        # raises ValueError if zero or multiple faces are present.
        embedding = face_service.generate_embedding(image_bytes)

    except ValueError as error:
        raise HTTPException(400, str(error))

    # Encrypt the embedding before storing. The original uploaded photograph
    # is never persisted: it exists only in this request's memory and is
    # discarded once the encrypted embedding is stored.
    encrypted_embedding = encrypt_embedding(
        embedding.astype(np.float32).tobytes()
    )

    try:
        profile = EmployeeFaceProfile(
            employee_id=employee_id,
            face_embedding=encrypted_embedding,
            model_name="OpenCV-SFace",
            is_active=True
        )

        db.add(profile)

        write_audit_log(
            db=db,
            action="face.enrolled",
            entity_type="employee_face_profile",
            entity_id=str(profile.id),
            employee_id=current_employee.id,
            new_values={
                "target_employee_id": employee_id,
                "model": "OpenCV-SFace",
                "consent_given": True,
                "source": "hr_admin_photo_upload",
                "original_photograph_discarded": True,
            },
            ip_address=request.client.host if request and request.client else None,
        )

        db.commit()
        db.refresh(profile)

    except Exception:
        db.rollback()
        raise

    return {
        "message": "Employee face registered successfully. Original photograph discarded.",
        "employee_id": employee.employee_id,
        "profile_id": profile.id,
        "status": "registered",
        "source": "hr_admin_photo_upload",
        "original_photograph_discarded": True,
    }


# --------------------------------
# REPLACE FACE (admin only, audit logged)
# --------------------------------

@router.post("/replace/{employee_id}")
async def replace_employee_face(
    employee_id: int,
    consent: bool = Form(...),
    image: UploadFile = File(...),
    request: Request = None,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("attendance.manage")
    )
):
    from app.core.audit import write_audit_log

    if not consent:
        raise HTTPException(400, "Employee biometric consent is required.")

    employee = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.is_active == True
    ).first()
    if not employee:
        raise HTTPException(404, "Active employee not found.")

    if image.content_type not in ["image/jpeg", "image/png", "image/webp"]:
        raise HTTPException(400, "Invalid image format.")

    image_bytes = await image.read()
    if not image_bytes or len(image_bytes) > 5 * 1024 * 1024:
        raise HTTPException(400, "Image must be under 5 MB.")

    try:
        # Detect exactly one face, then generate the embedding.
        embedding = face_service.generate_embedding(image_bytes)
    except ValueError as error:
        raise HTTPException(400, str(error))

    existing = db.query(EmployeeFaceProfile).filter(
        EmployeeFaceProfile.employee_id == employee_id
    ).first()
    if not existing:
        raise HTTPException(404, "Face profile not found. Use registration instead.")

    # Deactivate old and create new profile (preserve history)
    existing.is_active = False
    new_profile = EmployeeFaceProfile(
        employee_id=employee_id,
        face_embedding=encrypt_embedding(embedding.astype(np.float32).tobytes()),
        model_name="OpenCV-SFace",
        is_active=True
    )
    db.add(new_profile)

    write_audit_log(
        db=db,
        action="face.replaced",
        entity_type="employee_face_profile",
        entity_id=str(existing.id),
        employee_id=current_employee.id,
        old_values={"previous_profile_id": existing.id, "was_active": True},
        new_values={
            "new_profile_id": new_profile.id,
            "consent_given": True,
            "source": "hr_admin_photo_upload",
            "original_photograph_discarded": True,
        },
        ip_address=request.client.host if request and request.client else None,
    )

    db.commit()
    db.refresh(new_profile)

    return {
        "message": "Face replaced successfully.",
        "employee_id": employee.employee_id,
        "profile_id": new_profile.id,
        "status": "replaced"
    }


# --------------------------------
# VERIFY LOGGED-IN EMPLOYEE FACE
# --------------------------------

@router.post("/verify-me")
async def verify_my_face(
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(get_current_employee)
):

    if image.content_type not in [
        "image/jpeg",
        "image/png",
        "image/webp"
    ]:
        raise HTTPException(400, "Invalid image format.")

    image_bytes = await image.read()

    if not image_bytes or len(image_bytes) > 5 * 1024 * 1024:
        raise HTTPException(400, "Image must be under 5 MB.")

    profile = db.query(EmployeeFaceProfile).filter(
        EmployeeFaceProfile.employee_id == current_employee.id,
        EmployeeFaceProfile.is_active == True
    ).first()

    if not profile:
        logger.info("Face verify: employee_id=%s no active profile", current_employee.employee_id)
        raise HTTPException(
            404,
            "Your face profile has not been registered."
        )

    try:
        registered_bytes = decrypt_embedding(
            profile.face_embedding
        )

        registered_embedding = np.frombuffer(
            registered_bytes,
            dtype=np.float32
        )

        result = face_service.verify_frame(
            image_bytes,
            registered_embedding
        )

    except ValueError as error:
        logger.info(
            "Face verify: employee_id=%s detection_error=%s",
            current_employee.employee_id, str(error),
        )
        raise HTTPException(400, str(error))

    reason_messages = {
        "no_face": "No face detected. Please ensure your face is clearly in view of the camera.",
        "face_too_small": "Face too far from camera. Move closer so your face is clearly visible.",
        "poor_lighting": "Poor lighting. Please use a well-lit area.",
        "blurry": "Image too blurry. Remove blur/reflected glare and retry.",
        "multiple_faces": "Multiple faces detected. Only one person is allowed in frame.",
        "poor_quality": "Poor image quality. Please retake the photo.",
        "face_detected": "Face detected.",
    }

    if not result["detected"]:
        logger.info(
            "Face verify: employee_id=%s not_detected reason=%s quality=%s",
            current_employee.employee_id, result.get("reason"), result.get("quality"),
        )
        raise HTTPException(
            400,
            reason_messages.get(result.get("reason"), "Face could not be detected.")
        )

    if not result["matched"]:
        logger.info(
            "Face verify: employee_id=%s not_matched similarity=%s",
            current_employee.employee_id, result.get("similarity"),
        )
        return {
            "verified": False,
            "message": "Face does not match the registered employee.",
            "reason": "no_match",
            "similarity": result.get("similarity"),
        }

    logger.info(
        "Face verify: employee_id=%s matched similarity=%s",
        current_employee.employee_id, result.get("similarity"),
    )

    return {
        "verified": True,
        "employee_id": current_employee.employee_id,
        "message": "Face verification successful.",
        "reason": "face_detected",
        "similarity": result.get("similarity"),
        "face_relative_size": result.get("face_relative_size"),
        "quality": result.get("quality"),
    }