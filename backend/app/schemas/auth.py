from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    mfa_code: str | None = None


class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

    employee_id: int
    company_employee_id: str

    first_name: str
    last_name: str
    email: EmailStr

    roles: list[str] = []
    mfa_required: bool = False


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class RefreshTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)


class MFASetupRequest(BaseModel):
    verification_code: str


class MFAVerifyRequest(BaseModel):
    code: str


class MFASetupResponse(BaseModel):
    qr_code_url: str
    secret: str
    backup_codes: list[str]


class EmployeeSessionResponse(BaseModel):
    id: int
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
    expires_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
