from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.attendance import AttendanceRecord
from app.models.attendance_event import AttendanceEvent
from app.models.company_location import CompanyLocation

from app.modules.attendance.gps_service import verify_company_location


def get_company_location(db: Session):

    location = db.query(CompanyLocation).filter(
        CompanyLocation.is_active == True
    ).first()

    if not location:
        raise HTTPException(
            404,
            "Company attendance location is not configured."
        )

    return location


def verify_employee_location(
    db,
    latitude,
    longitude,
    accuracy
):

    location = get_company_location(db)

    return verify_company_location(
        latitude,
        longitude,
        location.latitude,
        location.longitude,
        location.allowed_radius,
        accuracy
    )


def check_in(
    db: Session,
    employee_id: int,
    latitude: float,
    longitude: float,
    accuracy: float,
    face_verified: bool = False,
    liveness_verified: bool = False,
    verification_method: str = "gps",
    face_similarity: float | None = None,
):
    gps_result = verify_employee_location(
        db, latitude, longitude, accuracy
    )

    now = datetime.now(timezone.utc)
    today = now.date()

    existing = db.query(AttendanceRecord).filter(
        AttendanceRecord.employee_id == employee_id,
        AttendanceRecord.attendance_date == today
    ).first()

    if existing:
        if existing.check_in_time:
            raise HTTPException(
                400,
                "Attendance already checked in today."
            )

    try:
        record = AttendanceRecord(
            employee_id=employee_id,
            attendance_date=today,
            check_in_time=now,
            check_in_latitude=latitude,
            check_in_longitude=longitude,
            attendance_status="present",
            work_mode="office",
            verification_method=verification_method
        )

        db.add(record)
        db.flush()

        event = AttendanceEvent(
            employee_id=employee_id,
            attendance_record_id=record.id,
            event_type="check_in",
            latitude=latitude,
            longitude=longitude,
            location_accuracy=accuracy,
            gps_verified=True,
            face_verified=face_verified,
            verification_status="success" if face_verified else "gps_only",
            failure_reason=None if face_verified else "Face not verified (gps-only mode)",
        )

        db.add(event)
        db.commit()
        db.refresh(record)

        return {
            "message": "Check-in successful.",
            "distance": gps_result["distance"],
            "face_verified": face_verified,
            "liveness_verified": liveness_verified,
            "verification_method": verification_method,
            "face_similarity": face_similarity,
            "attendance": record
        }

    except Exception:
        db.rollback()
        raise


def check_out(
    db: Session,
    employee_id: int,
    latitude: float,
    longitude: float,
    accuracy: float,
    face_verified: bool = False,
    liveness_verified: bool = False,
    verification_method: str = "gps",
    face_similarity: float | None = None,
):

    gps_result = verify_employee_location(
        db, latitude, longitude, accuracy
    )

    now = datetime.now(timezone.utc)
    today = now.date()

    record = db.query(AttendanceRecord).filter(
        AttendanceRecord.employee_id == employee_id,
        AttendanceRecord.attendance_date == today
    ).with_for_update().first()

    if not record or not record.check_in_time:
        raise HTTPException(
            400,
            "Please check in before checking out."
        )

    if record.check_out_time:
        raise HTTPException(
            400,
            "You have already checked out today."
        )

    try:
        record.check_out_time = now
        record.check_out_latitude = latitude
        record.check_out_longitude = longitude

        elapsed = now - record.check_in_time

        record.total_work_minutes = max(
            0,
            int(elapsed.total_seconds() // 60)
        )

        event = AttendanceEvent(
            employee_id=employee_id,
            attendance_record_id=record.id,
            event_type="check_out",
            latitude=latitude,
            longitude=longitude,
            location_accuracy=accuracy,
            gps_verified=True,
            face_verified=face_verified,
            verification_status="success" if face_verified else "gps_only",
            failure_reason=None if face_verified else "Face not verified (gps-only mode)",
        )

        db.add(event)
        db.commit()
        db.refresh(record)

        return {
            "message": "Check-out successful.",
            "distance": gps_result["distance"],
            "face_verified": face_verified,
            "liveness_verified": liveness_verified,
            "verification_method": verification_method,
            "face_similarity": face_similarity,
            "attendance": record
        }

    except Exception:
        db.rollback()
        raise