from typing import Optional, List

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    UploadFile,
    File,
    Form,
    Request,
)
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.employee import Employee
from app.models.refresh_token import RefreshToken
from app.models.audit_log import AuditLog
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeeResponse,
    EmployeeListResponse,
    EmployeeHistoryResponse,
    PhotoUploadResponse,
    DashboardStats,
    DepartmentBreakdown,
    RoleDistribution,
    RecentRegistration,
    RecentAuditEntry,
)
from app.modules.employees.service import (
    create_employee,
    get_all_employees,
    get_employee_by_id,
    update_employee,
    deactivate_employee,
    reactivate_employee,
    get_employee_history,
    generate_employee_id,
    validate_reporting_manager,
)
from app.core.storage import save_profile_photo, delete_profile_photo, get_photo_path
from app.auth.dependencies import get_current_employee, require_permission
from app.core.audit import write_audit_log
from fastapi.responses import FileResponse


router = APIRouter(
    prefix="/employees",
    tags=["Employee Management"]
)


@router.post(
    "/",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_employee(
    request: Request,
    employee_data: EmployeeCreate,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("employee.create")
    ),
):
    return create_employee(
        db,
        employee_data,
        actor_id=current_employee.id,
        ip_address=request.client.host if request.client else None,
    )


@router.get(
    "/",
    response_model=EmployeeListResponse,
)
def list_employees(
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("employee.view")
    ),
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    department: Optional[str] = None,
    designation: Optional[str] = None,
    employment_status: Optional[str] = None,
    is_active: Optional[bool] = None,
    role_id: Optional[int] = None,
    manager_id: Optional[int] = None,
):
    employees, total = get_all_employees(
        db,
        page=page,
        page_size=min(page_size, 100),
        search=search,
        department=department,
        designation=designation,
        employment_status=employment_status,
        is_active=is_active,
        role_id=role_id,
        manager_id=manager_id,
    )

    total_pages = (total + min(page_size, 100) - 1) // min(page_size, 100)

    return {
        "items": employees,
        "total": total,
        "page": page,
        "page_size": min(page_size, 100),
        "total_pages": total_pages,
    }


@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("employee.view")
    ),
):
    """Get dashboard statistics."""
    from sqlalchemy import func
    from datetime import datetime, timezone

    total = db.query(func.count(Employee.id)).scalar()
    active = (
        db.query(func.count(Employee.id))
        .filter(Employee.is_active == True)  # noqa: E712
        .scalar()
    )
    inactive = (
        db.query(func.count(Employee.id))
        .filter(Employee.is_active == False)  # noqa: E712
        .scalar()
    )

    # Count active sessions = non-revoked, unexpired refresh tokens
    now = datetime.now(timezone.utc)
    active_sessions = (
        db.query(func.count(RefreshToken.id))
        .filter(
            RefreshToken.is_revoked == False,  # noqa: E712
            RefreshToken.expires_at > now,
        )
        .scalar()
    ) or 0

    dept_rows = (
        db.query(Employee.department, func.count(Employee.id))
        .group_by(Employee.department)
        .all()
    )
    department_breakdown = [
        DepartmentBreakdown(department=dept or "Unassigned", count=cnt)
        for dept, cnt in dept_rows
    ]

    recent_rows = (
        db.query(Employee)
        .order_by(Employee.created_at.desc())
        .limit(5)
        .all()
    )
    recent_registrations = [
        RecentRegistration(
            id=emp.id,
            first_name=emp.first_name,
            last_name=emp.last_name,
            email=emp.email,
            created_at=emp.created_at,
        )
        for emp in recent_rows
    ]

    # Recent audit log entries (genuine activity records)
    audit_rows = (
        db.query(AuditLog)
        .order_by(AuditLog.created_at.desc())
        .limit(10)
        .all()
    )
    recent_activities = [
        RecentAuditEntry(
            id=entry.id,
            action=entry.action,
            entity_type=entry.entity_type,
            entity_id=entry.entity_id,
            description=_describe_audit_entry(entry),
            employee_name=_employee_name(db, entry.employee_id),
            ip_address=entry.ip_address,
            created_at=entry.created_at,
        )
        for entry in audit_rows
    ]

    role_rows = (
        db.query(Employee.department, func.count(Employee.id))
        .group_by(Employee.department)
        .all()
    )
    # Use department as role proxy since role distribution needs join
    role_distribution = [
        RoleDistribution(role=dept or "Unassigned", count=cnt)
        for dept, cnt in role_rows
    ]

    return DashboardStats(
        total_employees=total or 0,
        active_employees=active or 0,
        inactive_employees=inactive or 0,
        active_sessions=active_sessions,
        department_breakdown=department_breakdown,
        recent_registrations=recent_registrations,
        recent_activities=recent_activities,
        role_distribution=role_distribution,
    )


def _employee_name(db: Session, employee_id: Optional[int]) -> Optional[str]:
    if employee_id is None:
        return None
    from app.models.employee import Employee

    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        return None
    return f"{emp.first_name} {emp.last_name}"


def _describe_audit_entry(entry: AuditLog) -> str:
    """Build a human-readable description from audit log fields."""
    parts = [entry.action.replace("_", " ").title()]
    if entry.entity_type:
        parts.append(f"on {entry.entity_type}")
    if entry.entity_id:
        parts.append(f" {entry.entity_id}")
    return " ".join(parts)


@router.get(
    "/{employee_id}",
    response_model=EmployeeResponse,
)
def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("employee.view")
    ),
):
    employee = get_employee_by_id(db, employee_id)

    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    return employee


@router.patch(
    "/{employee_id}",
    response_model=EmployeeResponse,
)
def edit_employee(
    request: Request,
    employee_id: int,
    employee_data: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("employee.update")
    ),
):
    employee = update_employee(
        db,
        employee_id,
        employee_data,
        actor_id=current_employee.id,
        ip_address=request.client.host if request.client else None,
    )

    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    return employee


@router.patch("/{employee_id}/deactivate")
def deactivate_employee_account(
    request: Request,
    employee_id: int,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("employee.deactivate")
    ),
):
    employee = deactivate_employee(
        db,
        employee_id,
        actor_id=current_employee.id,
        ip_address=request.client.host if request.client else None,
    )

    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    return {
        "message": "Employee deactivated successfully.",
        "employee_id": employee.employee_id,
        "is_active": employee.is_active,
    }


@router.patch("/{employee_id}/reactivate")
def reactivate_employee_account(
    request: Request,
    employee_id: int,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("employee.deactivate")
    ),
):
    employee = reactivate_employee(
        db,
        employee_id,
        actor_id=current_employee.id,
        ip_address=request.client.host if request.client else None,
    )

    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    return {
        "message": "Employee reactivated successfully.",
        "employee_id": employee.employee_id,
        "is_active": employee.is_active,
    }


@router.post("/{employee_id}/photo", response_model=PhotoUploadResponse)
def upload_profile_photo(
    request: Request,
    employee_id: int,
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("employee.update")
    ),
):
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    # Delete old photo if exists
    if employee.profile_photo_url:
        delete_profile_photo(employee.profile_photo_url)

    # Save new photo
    photo_url = save_profile_photo(employee_id, image)

    employee.profile_photo_url = photo_url
    db.commit()
    db.refresh(employee)

    write_audit_log(
        db=db,
        action="employee.photo_upload",
        entity_type="employee",
        entity_id=str(employee.id),
        employee_id=current_employee.id,
        new_values={"profile_photo_url": photo_url},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    return {
        "message": "Profile photo uploaded successfully.",
        "profile_photo_url": photo_url,
    }


@router.delete("/{employee_id}/photo")
def remove_profile_photo(
    request: Request,
    employee_id: int,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("employee.update")
    ),
):
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    if employee.profile_photo_url:
        delete_profile_photo(employee.profile_photo_url)

    employee.profile_photo_url = None
    db.commit()

    write_audit_log(
        db=db,
        action="employee.photo_remove",
        entity_type="employee",
        entity_id=str(employee.id),
        employee_id=current_employee.id,
        old_values={"profile_photo_url": employee.profile_photo_url},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    return {"message": "Profile photo removed."}


@router.get("/{employee_id}/photo")
def serve_profile_photo(
    employee_id: int,
    db: Session = Depends(get_db),
):
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if not employee or not employee.profile_photo_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile photo not found.",
        )

    photo_path = get_photo_path(employee.profile_photo_url)
    if not photo_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile photo file not found.",
        )

    return FileResponse(path=str(photo_path))


@router.get("/{employee_id}/history", response_model=EmployeeHistoryResponse)
def employee_history(
    employee_id: int,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("employee.view")
    ),
    page: int = 1,
    page_size: int = 20,
):
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    history, total = get_employee_history(
        db,
        employee_id=employee_id,
        page=page,
        page_size=min(page_size, 100),
    )

    total_pages = (total + min(page_size, 100) - 1) // min(page_size, 100)

    return {
        "items": history,
        "total": total,
        "page": page,
        "page_size": min(page_size, 100),
        "total_pages": total_pages,
    }


@router.get("/generate-id")
def generate_next_employee_id(
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("employee.create")
    ),
):
    """Generate the next available employee ID."""
    new_id = generate_employee_id(db)
    return {"employee_id": new_id}
