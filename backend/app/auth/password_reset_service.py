from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.audit import write_audit_log
from app.core.security import hash_password, verify_password
from app.core.config import settings
from app.models.employee import Employee
from app.auth.token_service import revoke_all_refresh_tokens


def generate_reset_token(
    db: Session,
    employee: Employee,
) -> str:
    """Generate a single-use password reset token and store its hash."""
    import secrets

    plain_token = secrets.token_urlsafe(32)
    token_hash = hash_password(plain_token)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)

    employee.password_reset_token_hash = token_hash
    employee.password_reset_expires = expires_at
    db.flush()

    write_audit_log(
        db=db,
        action="password_reset_requested",
        entity_type="employee",
        entity_id=str(employee.id),
        employee_id=employee.id,
        new_values={"email": employee.email},
        ip_address=None,
    )
    db.commit()

    return plain_token


def verify_reset_token(
    db: Session,
    employee: Employee,
    plain_token: str,
) -> bool:
    """Verify a password reset token. Returns True if valid and not expired."""
    if not employee.password_reset_token_hash:
        return False
    if not employee.password_reset_expires:
        return False
    if datetime.now(timezone.utc) > employee.password_reset_expires:
        return False
    if not verify_password(plain_token, employee.password_reset_token_hash):
        return False
    return True


def consume_reset_token(
    db: Session,
    employee: Employee,
) -> None:
    """Invalidate a password reset token after use."""
    employee.password_reset_token_hash = None
    employee.password_reset_expires = None
    db.flush()


def reset_password(
    db: Session,
    employee: Employee,
    new_password: str,
) -> None:
    """Reset an employee's password and invalidate all sessions."""
    employee.password_hash = hash_password(new_password)
    consume_reset_token(db, employee)
    revoke_all_refresh_tokens(db, employee.id)
    db.commit()

    write_audit_log(
        db=db,
        action="password_reset",
        entity_type="employee",
        entity_id=str(employee.id),
        employee_id=employee.id,
        new_values={"email": employee.email},
        ip_address=None,
    )
    db.commit()
