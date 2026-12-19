from datetime import date, datetime
from pydantic import BaseModel, Field, ConfigDict


class CompanyLocationCreate(BaseModel):
    location_name: str
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    allowed_radius: int = Field(default=100, gt=0)


class CompanyLocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    location_name: str
    latitude: float
    longitude: float
    allowed_radius: int
    is_active: bool


class AttendanceRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    location_accuracy: float = Field(ge=0)


class FaceAttendanceRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    location_accuracy: float = Field(ge=0)
    face_image: str = Field(..., min_length=1, max_length=1000000)
    liveness_token: str | None = None


class AttendanceResponse(BaseModel):
    id: int
    employee_id: int
    attendance_date: date
    check_in_time: datetime | None
    check_out_time: datetime | None
    attendance_status: str
    total_work_minutes: int