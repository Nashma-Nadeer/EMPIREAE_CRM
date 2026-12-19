from typing import Optional

from fastapi import (
    Depends,
    HTTPException,
    status,
    Request,
    Response,
)
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)
from fastapi.responses import JSONResponse

from sqlalchemy.orm import Session

from app.database.database import get_db
from app.auth.token_service import verify_access_token, verify_refresh_token
from app.models.employee import Employee
from app.core.config import settings


# JWT Bearer authentication (for API clients sending Authorization header)
bearer_scheme = HTTPBearer(auto_error=False)


def get_csrf_token(request: Request) -> Optional[str]:
    """Extract CSRF token from header or cookie."""
    # Try header first
    token = request.headers.get(settings.CSRF_HEADER_NAME)
    if token:
        return token
    # Fall back to cookie
    return request.cookies.get(settings.CSRF_COOKIE_NAME)


def verify_csrf_token(request: Request) -> None:
    """Verify CSRF token for state-changing requests."""
    # Only enforce for non-GET methods
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return

    token = get_csrf_token(request)
    cookie_token = request.cookies.get(settings.CSRF_COOKIE_NAME)

    if not token or not cookie_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token missing.",
        )

    if token != cookie_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token mismatch.",
        )


# Get currently logged-in employee from JWT (Authorization header or cookie)
def get_current_employee(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Employee:
    """Get currently logged-in employee from JWT token."""
    token = None

    # Try Authorization header first
    if credentials:
        token = credentials.credentials
    else:
        # Try cookie
        token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated.",
        )

    payload = verify_access_token(token)

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )

    employee_id = payload.get("sub")

    if not employee_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    employee = db.query(Employee).filter(
        Employee.id == int(employee_id)
    ).first()

    if not employee or not employee.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Employee account is inactive or does not exist.",
        )

    return employee


# Check whether employee has a specific permission
def require_permission(permission_name: str):

    def permission_checker(
        current_employee: Employee = Depends(get_current_employee),
    ):
        active_roles = [
            role for role in current_employee.roles
            if role.is_active
        ]

        if any(
            role.name == "Super Admin"
            for role in active_roles
        ):
            return current_employee

        employee_permissions = {
            permission.name
            for role in active_roles
            for permission in role.permissions
        }

        if permission_name not in employee_permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )

        return current_employee

    return permission_checker


# Require MFA verification for sensitive operations
def require_mfa(
    current_employee: Employee = Depends(get_current_employee),
):
    if not current_employee.mfa_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="MFA is not enabled for this account.",
        )
    return current_employee


# Set authentication cookies on response
def set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
) -> Response:
    """Set HttpOnly cookies for access token, refresh token, and CSRF token."""
    secure = settings.SESSION_COOKIE_SECURE
    samesite = settings.SESSION_COOKIE_SAMESITE

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/auth/refresh",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,  # Needs to be readable by JS for header
        secure=secure,
        samesite=samesite,
        path="/",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )
    return response


def clear_auth_cookies(response: Response) -> Response:
    """Clear all authentication cookies."""
    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path="/auth/refresh")
    response.delete_cookie(key=settings.CSRF_COOKIE_NAME, path="/")
    return response
