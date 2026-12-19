from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import jwt, JWTError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import verify_password
from app.models.employee import Employee


# CREATE ACCESS TOKEN
def create_access_token(data: dict) -> str:

    to_encode = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )

    to_encode.update({"exp": expire})

    return jwt.encode(
        to_encode,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM
    )


# VERIFY ACCESS TOKEN
def verify_access_token(token: str):

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM]
        )

        return payload

    except JWTError:
        return None


# AUTHENTICATE EMPLOYEE (legacy - kept for backward compatibility)
def authenticate_employee(
    db: Session,
    email: str,
    password: str
):

    employee = db.query(Employee).filter(
        Employee.email == email
    ).first()

    # Check employee existence and account status
    if not employee or not employee.is_active:
        return None

    # Verify password
    if not verify_password(password, employee.password_hash):
        return None

    # Generate JWT access token
    access_token = create_access_token({
        "sub": str(employee.id),
        "employee_id": employee.employee_id
    })

    # Get employee roles from database
    employee_roles = [
        role.name for role in employee.roles
    ]

    # Return login response
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "employee_id": employee.id,
        "company_employee_id": employee.employee_id,
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "email": employee.email,
        "roles": employee_roles
    }


# AUTHENTICATE EMPLOYEE WITH TRACKING (new enhanced login)
def authenticate_employee_with_tracking(
    db: Session,
    email: str,
    password: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    mfa_code: Optional[str] = None,
):

    from app.auth.login_service import authenticate_employee_with_tracking as _enhanced

    return _enhanced(
        db=db,
        email=email,
        password=password,
        ip_address=ip_address,
        user_agent=user_agent,
        mfa_code=mfa_code,
    )