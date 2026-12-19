from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.failed_login import FailedLogin
from app.core.config import settings


def get_failed_login_record(
    db: Session, email: str, ip_address: Optional[str] = None
) -> Optional[FailedLogin]:
    return (
        db.query(FailedLogin)
        .filter(FailedLogin.email == email)
        .first()
    )


def record_failed_login(
    db: Session,
    email: str,
    ip_address: Optional[str] = None,
) -> None:
    """Increment failed login count and apply lockout if threshold reached."""
    record = get_failed_login_record(db, email, ip_address)
    now = datetime.now(timezone.utc)

    if not record:
        record = FailedLogin(
            email=email,
            ip_address=ip_address,
            attempt_count=1,
        )
        db.add(record)
    else:
        record.attempt_count += 1
        record.updated_at = now

    if record.attempt_count >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
        record.locked_until = datetime.now(timezone.utc).replace(
            minute=now.minute + settings.LOCKOUT_DURATION_MINUTES
        )

    db.flush()


def is_locked_out(
    db: Session, email: str, ip_address: Optional[str] = None
) -> tuple[bool, Optional[datetime]]:
    """Check if an email/IP is currently locked out."""
    record = get_failed_login_record(db, email, ip_address)
    if not record or not record.locked_until:
        return False, None
    now = datetime.now(timezone.utc)
    if record.locked_until > now:
        return True, record.locked_until
    return False, None


def clear_failed_logins(
    db: Session, email: str
) -> None:
    """Reset failed login counter after successful authentication."""
    record = get_failed_login_record(db, email)
    if record:
        record.attempt_count = 0
        record.locked_until = None
        db.flush()
