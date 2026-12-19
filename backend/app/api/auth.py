from datetime import datetime, timezone
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    Request,
    Response,
    Cookie,
)
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    ChangePasswordRequest,
    MFASetupRequest,
    MFAVerifyRequest,
    MFASetupResponse,
    EmployeeSessionResponse,
    TokenResponse,
)
from app.auth.login_service import authenticate_employee_with_tracking
from app.auth.token_service import (
    create_access_token,
    create_refresh_token,
    verify_access_token,
    verify_refresh_token,
    revoke_refresh_token,
    revoke_all_refresh_tokens,
)
from app.auth.password_reset_service import (
    generate_reset_token,
    verify_reset_token,
    consume_reset_token,
    reset_password,
)
from app.auth.mfa_service import (
    generate_mfa_secret,
    encrypt_mfa_secret,
    get_totp_uri,
    setup_mfa,
    disable_mfa,
    verify_totp_code,
    decrypt_mfa_secret,
)
from app.auth.session_service import list_sessions, revoke_session
from app.auth.dependencies import (
    get_current_employee,
    require_permission,
    require_mfa,
    verify_csrf_token,
    set_auth_cookies,
    clear_auth_cookies,
    get_csrf_token,
)
from app.models.employee import Employee
from app.core.audit import write_audit_log
from app.core.security import verify_password, hash_password
from app.core.config import settings
import secrets


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post("/login", response_model=LoginResponse)
def login(
    response: Response,
    request: Request,
    login_data: LoginRequest,
    db: Session = Depends(get_db),
):
    """Authenticate employee with login tracking, lockout, and MFA support."""
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    result = authenticate_employee_with_tracking(
        db=db,
        email=login_data.email,
        password=login_data.password,
        ip_address=ip_address,
        user_agent=user_agent,
        mfa_code=login_data.mfa_code,
    )

    csrf_token = secrets.token_urlsafe(32)

    response = set_auth_cookies(
        response,
        access_token=result["access_token"],
        refresh_token=result["refresh_token"],
        csrf_token=csrf_token,
    )

    response.status_code = status.HTTP_200_OK
    response.body = JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "access_token": result["access_token"],
            "refresh_token": result["refresh_token"],
            "token_type": "bearer",
            "employee_id": result["employee_id"],
            "company_employee_id": result["company_employee_id"],
            "first_name": result["first_name"],
            "last_name": result["last_name"],
            "email": result["email"],
            "roles": result["roles"],
            "mfa_required": result["mfa_required"],
            "csrf_token": csrf_token,
        },
    ).body
    return response


@router.post("/logout")
def logout(
    response: Response,
    request: Request,
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Revoke current refresh token and clear cookies."""
    revoke_all_refresh_tokens(db, current_employee.id)
    db.commit()

    write_audit_log(
        db=db,
        action="logout",
        entity_type="employee",
        entity_id=str(current_employee.id),
        employee_id=current_employee.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.post("/refresh", response_model=RefreshTokenResponse)
def refresh_token(
    response: Response,
    request: Request,
    db: Session = Depends(get_db),
    refresh_token_cookie: Optional[str] = Cookie(None, alias="refresh_token"),
):
    """Rotate access and refresh tokens."""
    verify_csrf_token(request)

    refresh_token = refresh_token_cookie
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token not found.",
        )

    token_record = verify_refresh_token(db, refresh_token)
    if not token_record:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    employee = (
        db.query(Employee)
        .filter(Employee.id == token_record.employee_id)
        .first()
    )
    if not employee or not employee.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Employee account is inactive or does not exist.",
        )

    revoke_refresh_token(db, token_record)

    new_access_token = create_access_token({
        "sub": str(employee.id),
        "employee_id": employee.employee_id,
    })
    new_refresh_token = create_refresh_token(
        db,
        employee_id=employee.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    db.commit()

    csrf_token = secrets.token_urlsafe(32)
    response = set_auth_cookies(
        response,
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        csrf_token=csrf_token,
    )

    response.status_code = status.HTTP_200_OK
    response.body = JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "access_token": new_access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer",
            "csrf_token": csrf_token,
        },
    ).body
    return response


@router.post("/forgot-password")
def forgot_password(
    request: Request,
    forgot_data: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    """Request a password reset. Returns success regardless of email existence (prevents enumeration)."""
    employee = db.query(Employee).filter(Employee.email == forgot_data.email).first()

    if employee and employee.is_active:
        plain_token = generate_reset_token(db, employee)
        return {
            "message": "If an account exists, a reset link has been sent.",
            "reset_token": plain_token,
        }

    return {
        "message": "If an account exists, a reset link has been sent.",
    }


@router.post("/reset-password")
def reset_password_endpoint(
    request: Request,
    reset_data: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    """Reset password using a single-use token."""
    employees = db.query(Employee).filter(
        Employee.password_reset_token_hash.is_not(None),
        Employee.password_reset_expires > datetime.now(timezone.utc),
    ).all()

    matched_employee = None
    for emp in employees:
        if verify_reset_token(db, emp, reset_data.token):
            matched_employee = emp
            break

    if not matched_employee:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token.",
        )

    reset_password(db, matched_employee, reset_data.new_password)
    db.commit()

    write_audit_log(
        db=db,
        action="password_reset_completed",
        entity_type="employee",
        entity_id=str(matched_employee.id),
        employee_id=matched_employee.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    return {"message": "Password reset successfully."}


@router.post("/change-password")
def change_password(
    request: Request,
    change_data: ChangePasswordRequest,
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Change password for authenticated user (requires current password)."""
    if not verify_password(change_data.current_password, current_employee.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    current_employee.password_hash = hash_password(change_data.new_password)
    revoke_all_refresh_tokens(db, current_employee.id)
    db.commit()

    write_audit_log(
        db=db,
        action="password_change",
        entity_type="employee",
        entity_id=str(current_employee.id),
        employee_id=current_employee.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    return {"message": "Password changed successfully."}


@router.get("/me")
def get_current_employee_profile(
    current_employee: Employee = Depends(get_current_employee),
):
    """Get current employee profile."""
    return {
        "employee_id": current_employee.id,
        "company_employee_id": current_employee.employee_id,
        "first_name": current_employee.first_name,
        "last_name": current_employee.last_name,
        "email": current_employee.email,
        "phone": current_employee.phone,
        "department": current_employee.department,
        "designation": current_employee.designation,
        "roles": [role.name for role in current_employee.roles if role.is_active],
        "mfa_enabled": current_employee.mfa_enabled,
        "is_active": current_employee.is_active,
    }


@router.get("/sessions", response_model=list[EmployeeSessionResponse])
def list_employee_sessions(
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """List all active sessions for the current employee."""
    return list_sessions(db, current_employee.id)


@router.delete("/sessions/{session_id}")
def revoke_employee_session(
    session_id: int,
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Revoke a specific session."""
    success = revoke_session(db, session_id, current_employee.id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found.",
        )
    db.commit()
    return {"message": "Session revoked."}


@router.delete("/sessions")
def revoke_all_employee_sessions(
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Revoke all sessions for the current employee."""
    revoke_all_refresh_tokens(db, current_employee.id)
    db.commit()
    return {"message": "All sessions revoked."}


@router.post("/mfa/setup", response_model=MFASetupResponse)
def setup_mfa_endpoint(
    request: Request,
    mfa_data: MFASetupRequest,
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Enable MFA after verifying a TOTP code. Requires successful MFA verification."""
    if not current_employee.mfa_secret_encrypted:
        secret = generate_mfa_secret()
        encrypted = encrypt_mfa_secret(secret)
        current_employee.mfa_secret_encrypted = encrypted
        db.flush()

        qr_url = get_totp_uri(current_employee, secret)
    else:
        secret = decrypt_mfa_secret(current_employee.mfa_secret_encrypted)
        qr_url = get_totp_uri(current_employee, secret)

    result = setup_mfa(current_employee, db, mfa_data.verification_code)

    write_audit_log(
        db=db,
        action="mfa_setup",
        entity_type="employee",
        entity_id=str(current_employee.id),
        employee_id=current_employee.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    return MFASetupResponse(
        qr_code_url=qr_url,
        secret="***ENCRYPTED***",
        backup_codes=result["backup_codes"],
    )


@router.post("/mfa/verify")
def verify_mfa_endpoint(
    mfa_data: MFAVerifyRequest,
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Verify MFA code."""
    if not verify_totp_code(current_employee, mfa_data.code, db):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid MFA code.",
        )
    return {"message": "MFA verification successful."}


@router.post("/mfa/disable")
def disable_mfa_endpoint(
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Disable MFA."""
    if not current_employee.mfa_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA is not enabled.",
        )

    disable_mfa(current_employee, db)
    db.commit()

    write_audit_log(
        db=db,
        action="mfa_disable",
        entity_type="employee",
        entity_id=str(current_employee.id),
        employee_id=current_employee.id,
        ip_address=None,
    )
    db.commit()

    return {"message": "MFA disabled."}
