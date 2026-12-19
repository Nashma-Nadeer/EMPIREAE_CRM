from datetime import datetime, timezone
from typing import Optional, Tuple
from uuid import uuid4

from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, and_, func

from app.models.employee import Employee
from app.models.role import Role
from app.schemas.employee import EmployeeCreate, EmployeeUpdate
from app.core.security import hash_password
from app.core.audit import write_audit_log


def generate_employee_id(db: Session, prefix: str = "EMP") -> str:
    """Generate a unique employee ID with sequential numbering."""
    # Find the highest existing numeric suffix for this prefix
    employees = db.query(Employee.employee_id).filter(
        Employee.employee_id.like(f"{prefix}-%")
    ).all()

    max_num = 0
    for (emp_id,) in employees:
        try:
            num = int(emp_id.split("-")[-1])
            if num > max_num:
                max_num = num
        except (ValueError, IndexError):
            continue

    new_id = f"{prefix}-{max_num + 1:04d}"

    # Ensure uniqueness (retry if collision)
    while db.query(Employee).filter(Employee.employee_id == new_id).first():
        max_num += 1
        new_id = f"{prefix}-{max_num:04d}"

    return new_id


def validate_reporting_manager(
    db: Session,
    employee_id: int,
    manager_id: Optional[int],
) -> Optional[Employee]:
    """Validate that the reporting manager exists, is active, and is not the employee themselves."""
    if manager_id is None:
        return None

    if manager_id == employee_id:
        raise ValueError("An employee cannot be their own reporting manager.")

    manager = db.query(Employee).filter(
        Employee.id == manager_id,
        Employee.is_active == True,
    ).first()

    if not manager:
        raise ValueError("Reporting manager not found or inactive.")

    return manager


def create_employee(
    db: Session,
    employee_data: EmployeeCreate,
    actor_id: Optional[int] = None,
    ip_address: Optional[str] = None,
):

    # Check whether email or employee ID already exists
    existing_employee = db.query(Employee).filter(
        or_(
            Employee.email == employee_data.email,
            Employee.employee_id == employee_data.employee_id,
        )
    ).first()

    if existing_employee:
        if existing_employee.email == employee_data.email:
            raise ValueError("Email already registered")
        if existing_employee.employee_id == employee_data.employee_id:
            raise ValueError("Employee ID already exists")

    # Validate reporting manager
    manager = None
    if hasattr(employee_data, "reporting_manager_id") and employee_data.reporting_manager_id:
        manager = validate_reporting_manager(
            db, 0, employee_data.reporting_manager_id
        )

    # Hash employee password
    hashed_password = hash_password(employee_data.password)

    # Create employee record
    new_employee = Employee(
        employee_id=employee_data.employee_id,
        first_name=employee_data.first_name,
        last_name=employee_data.last_name,
        email=employee_data.email,
        phone=employee_data.phone,
        password_hash=hashed_password,
        department=employee_data.department,
        designation=employee_data.designation,
        date_of_joining=employee_data.date_of_joining,
        reporting_manager_id=manager.id if manager else None,
    )

    db.add(new_employee)
    db.flush()

    # Write audit log
    write_audit_log(
        db=db,
        action="employee.create",
        entity_type="employee",
        entity_id=str(new_employee.id),
        employee_id=actor_id,
        new_values={
            "employee_id": new_employee.employee_id,
            "email": new_employee.email,
            "department": new_employee.department,
            "designation": new_employee.designation,
        },
        ip_address=ip_address,
    )

    db.commit()
    db.refresh(new_employee)

    return new_employee


def get_all_employees(
    db: Session,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    department: Optional[str] = None,
    designation: Optional[str] = None,
    employment_status: Optional[str] = None,
    is_active: Optional[bool] = None,
    role_id: Optional[int] = None,
    manager_id: Optional[int] = None,
) -> Tuple[list[Employee], int]:

    query = db.query(Employee).options(joinedload(Employee.roles))

    # Search across name, email, employee_id, department, designation
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            or_(
                Employee.first_name.ilike(search_term),
                Employee.last_name.ilike(search_term),
                Employee.email.ilike(search_term),
                Employee.employee_id.ilike(search_term),
                Employee.department.ilike(search_term),
                Employee.designation.ilike(search_term),
            )
        )

    if department:
        query = query.filter(Employee.department == department)

    if designation:
        query = query.filter(Employee.designation == designation)

    if employment_status:
        query = query.filter(Employee.employment_status == employment_status)

    if is_active is not None:
        query = query.filter(Employee.is_active == is_active)

    if manager_id is not None:
        query = query.filter(Employee.reporting_manager_id == manager_id)

    if role_id is not None:
        query = query.join(Employee.roles).filter(Role.id == role_id)

    total = query.count()

    employees = (
        query.order_by(Employee.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return employees, total


def get_employee_by_id(db: Session, employee_id: int) -> Optional[Employee]:
    return (
        db.query(Employee)
        .options(joinedload(Employee.roles))
        .filter(Employee.id == employee_id)
        .first()
    )


def update_employee(
    db: Session,
    employee_id: int,
    employee_data: EmployeeUpdate,
    actor_id: Optional[int] = None,
    ip_address: Optional[str] = None,
):

    employee = db.query(Employee).filter(Employee.id == employee_id).first()

    if employee is None:
        return None

    # Capture old values for audit
    old_values = {
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "email": employee.email,
        "phone": employee.phone,
        "department": employee.department,
        "designation": employee.designation,
        "employment_status": employee.employment_status,
        "is_active": employee.is_active,
        "reporting_manager_id": employee.reporting_manager_id,
    }

    # Validate reporting manager if being changed
    if "reporting_manager_id" in employee_data.model_dump(exclude_unset=True):
        new_manager_id = employee_data.reporting_manager_id
        if new_manager_id is not None:
            manager = validate_reporting_manager(db, employee_id, new_manager_id)
        else:
            manager = None

    # Check duplicate email
    update_data = employee_data.model_dump(exclude_unset=True)

    if "email" in update_data and update_data["email"] is not None:
        existing_email = (
            db.query(Employee)
            .filter(Employee.email == update_data["email"], Employee.id != employee_id)
            .first()
        )
        if existing_email:
            raise ValueError("Email already registered")

    # Update employee fields
    for field, value in update_data.items():
        setattr(employee, field, value)

    db.flush()

    new_values = {
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "email": employee.email,
        "phone": employee.phone,
        "department": employee.department,
        "designation": employee.designation,
        "employment_status": employee.employment_status,
        "is_active": employee.is_active,
        "reporting_manager_id": employee.reporting_manager_id,
    }

    # Write audit log
    write_audit_log(
        db=db,
        action="employee.update",
        entity_type="employee",
        entity_id=str(employee.id),
        employee_id=actor_id,
        old_values=old_values,
        new_values=new_values,
        ip_address=ip_address,
    )

    db.commit()
    db.refresh(employee)

    return employee


def deactivate_employee(
    db: Session,
    employee_id: int,
    actor_id: Optional[int] = None,
    ip_address: Optional[str] = None,
):

    employee = db.query(Employee).filter(Employee.id == employee_id).first()

    if employee is None:
        return None

    old_values = {
        "is_active": employee.is_active,
        "employment_status": employee.employment_status,
    }

    employee.is_active = False
    employee.employment_status = "inactive"

    new_values = {
        "is_active": employee.is_active,
        "employment_status": employee.employment_status,
    }

    write_audit_log(
        db=db,
        action="employee.deactivate",
        entity_type="employee",
        entity_id=str(employee.id),
        employee_id=actor_id,
        old_values=old_values,
        new_values=new_values,
        ip_address=ip_address,
    )

    db.commit()
    db.refresh(employee)

    return employee


def reactivate_employee(
    db: Session,
    employee_id: int,
    actor_id: Optional[int] = None,
    ip_address: Optional[str] = None,
):

    employee = db.query(Employee).filter(Employee.id == employee_id).first()

    if employee is None:
        return None

    old_values = {
        "is_active": employee.is_active,
        "employment_status": employee.employment_status,
    }

    employee.is_active = True
    employee.employment_status = "active"

    new_values = {
        "is_active": employee.is_active,
        "employment_status": employee.employment_status,
    }

    write_audit_log(
        db=db,
        action="employee.reactivate",
        entity_type="employee",
        entity_id=str(employee.id),
        employee_id=actor_id,
        old_values=old_values,
        new_values=new_values,
        ip_address=ip_address,
    )

    db.commit()
    db.refresh(employee)

    return employee


def get_employee_history(
    db: Session,
    employee_id: int,
    page: int = 1,
    page_size: int = 20,
):
    """Get audit history for an employee."""
    from app.models.audit_log import AuditLog

    query = (
        db.query(AuditLog)
        .filter(
            AuditLog.entity_type == "employee",
            AuditLog.entity_id == str(employee_id),
        )
        .order_by(AuditLog.created_at.desc())
    )

    total = query.count()

    history = (
        query.offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return history, total
