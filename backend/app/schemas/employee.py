from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# Used when creating an employee
class EmployeeCreate(BaseModel):
    employee_id: str = Field(min_length=3, max_length=20)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=20)
    password: str = Field(min_length=8)
    department: Optional[str] = None
    designation: Optional[str] = None
    date_of_joining: Optional[date] = None
    reporting_manager_id: Optional[int] = None


# Used when updating employee information
class EmployeeUpdate(BaseModel):
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=20)
    department: Optional[str] = None
    designation: Optional[str] = None
    employment_status: Optional[str] = None
    is_active: Optional[bool] = None
    reporting_manager_id: Optional[int] = None


# Used when returning employee information
class EmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: str
    first_name: str
    last_name: str
    email: EmailStr
    phone: Optional[str]
    department: Optional[str]
    designation: Optional[str]
    date_of_joining: Optional[date]
    employment_status: str
    is_active: bool
    reporting_manager_id: Optional[int]
    profile_photo_url: Optional[str]
    mfa_enabled: bool
    email_verified: bool
    created_at: datetime
    updated_at: datetime


# Paginated employee list response
class EmployeeListResponse(BaseModel):
    items: List[EmployeeResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# Employee history entry
class EmployeeHistoryEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action: str
    entity_type: str
    entity_id: Optional[str]
    old_values: Optional[dict]
    new_values: Optional[dict]
    ip_address: Optional[str]
    created_at: datetime


# Employee history paginated response
class EmployeeHistoryResponse(BaseModel):
    items: List[EmployeeHistoryEntry]
    total: int
    page: int
    page_size: int
    total_pages: int


# Photo upload response
class PhotoUploadResponse(BaseModel):
    message: str
    profile_photo_url: str


# Dashboard statistics
class DepartmentBreakdown(BaseModel):
    department: str
    count: int


class RoleDistribution(BaseModel):
    role: str
    count: int


class RecentRegistration(BaseModel):
    id: int
    first_name: str
    last_name: str
    email: str
    created_at: datetime


class RecentAuditEntry(BaseModel):
    id: int
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    description: str
    employee_name: Optional[str] = None
    ip_address: Optional[str] = None
    created_at: datetime


class DashboardStats(BaseModel):
    total_employees: int
    active_employees: int
    inactive_employees: int
    active_sessions: int
    department_breakdown: List[DepartmentBreakdown]
    recent_registrations: List[RecentRegistration]
    recent_activities: List[RecentAuditEntry]
    role_distribution: List[RoleDistribution]
