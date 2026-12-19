from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.audit import write_audit_log
from app.core.rate_limit import (
    is_locked_out,
    record_failed_login,
    clear_failed_logins,
)
from app.core.config import settings
from app.core.security import verify_password
from app.models.employee import Employee
from app.models.login_history import LoginHistory
from app.auth.token_service import (
    create_access_token,
    create_refresh_token,
    revoke_all_refresh_tokens,
)
from app.auth.mfa_service import verify_totp_code


def authenticate_employee_with_tracking(
    db: Session,
    email: str,
    password: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    mfa_code: Optional[str] = None,
) -> dict:
    """
    Authenticate an employee with login tracking, lockout, and MFA support.
    Returns the login response dict including access token and refresh token.
    """
    # Check lockout
    locked, locked_until = is_locked_out(db, email, ip_address)
    if locked:
        record_login_history(
            db=db,
            email_attempted=email,
            ip_address=ip_address,
            user_agent=user_agent,
            success=False,
            failure_reason="Account locked due to multiple failed attempts.",
            employee_id=None,
        )
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account is temporarily locked. Please try again later.",
        )

    # Find employee
    employee = db.query(Employee).filter(Employee.email == email).first()

    if not employee or not employee.is_active:
        record_failed_login(db, email, ip_address)
        record_login_history(
            db=db,
            email_attempted=email,
            ip_address=ip_address,
            user_agent=user_agent,
            success=False,
            failure_reason="Invalid credentials or inactive account.",
            employee_id=None,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password, or inactive account.",
        )

    # Verify password
    if not verify_password(password, employee.password_hash):
        record_failed_login(db, email, ip_address)
        record_login_history(
            db=db,
            email_attempted=email,
            ip_address=ip_address,
            user_agent=user_agent,
            success=False,
            failure_reason="Invalid password.",
            employee_id=employee.id,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # MFA step-up
    if employee.mfa_enabled:
        if not mfa_code:
            record_login_history(
                db=db,
                email_attempted=email,
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                failure_reason="MFA code required.",
                employee_id=employee.id,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="MFA verification required.",
            )
        if not verify_totp_code(employee, mfa_code, db):
            record_failed_login(db, email, ip_address)
            record_login_history(
                db=db,
                email_attempted=email,
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                failure_reason="Invalid MFA code.",
                employee_id=employee.id,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid MFA code.",
            )

    # Success: clear failed logins, record history
    clear_failed_logins(db, email)
    record_login_history(
        db=db,
        email_attempted=email,
        ip_address=ip_address,
        user_agent=user_agent,
        success=True,
        failure_reason=None,
        employee_id=employee.id,
    )

    # Generate tokens
    access_token = create_access_token(
        {
            "sub": str(employee.id),
            "employee_id": employee.employee_id,
        }
    )
    refresh_token = create_refresh_token(
        db,
        employee_id=employee.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()

    # Write audit log
    write_audit_log(
        db=db,
        action="login",
        entity_type="employee",
        entity_id=str(employee.id),
        employee_id=employee.id,
        new_values={"email": email, "ip_address": ip_address},
        ip_address=ip_address,
    )
    db.commit()

    employee_roles = [role.name for role in employee.roles]

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "employee_id": employee.id,
        "company_employee_id": employee.employee_id,
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "email": employee.email,
        "roles": employee_roles,
        "mfa_required": employee.mfa_enabled,
    }


def record_login_history(
    db: Session,
    email_attempted: str,
    ip_address: Optional[str],
    user_agent: Optional[str],
    success: bool,
    failure_reason: Optional[str],
    employee_id: Optional[int],
) -> LoginHistory:
    entry = LoginHistory(
        employee_id=employee_id,
        email_attempted=email_attempted,
        ip_address=ip_address,
        user_agent=user_agent,
        success=success,
        failure_reason=failure_reason,
    )
    db.add(entry)
    db.flush()
    return entry
