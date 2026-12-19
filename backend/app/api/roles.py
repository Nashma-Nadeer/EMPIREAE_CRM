from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.employee import Employee
from app.models.role import Role, Permission

from app.schemas.role import (
    RoleCreate,
    RoleUpdate,
    RoleAssignmentRequest,
    RolePermissionUpdate
)

from app.auth.dependencies import require_permission
from app.core.audit import write_audit_log


router = APIRouter(
    prefix="/roles",
    tags=["Role Management"]
)


# --------------------------------------------------
# GET ALL ROLES
# --------------------------------------------------

@router.get("/")
def get_all_roles(
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("role.view")
    )
):
    roles = db.query(Role).order_by(Role.id).all()

    return roles


# --------------------------------------------------
# CREATE NEW ROLE
# --------------------------------------------------

@router.post("/", status_code=status.HTTP_201_CREATED)
def create_role(
    role_data: RoleCreate,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("role.create")
    )
):

    existing_role = db.query(Role).filter(
        Role.name.ilike(role_data.name.strip())
    ).first()

    if existing_role:
        raise HTTPException(
            status_code=400,
            detail="A role with this name already exists."
        )

    new_role = Role(
        name=role_data.name.strip(),
        description=role_data.description,
        is_active=True
    )

    db.add(new_role)
    db.commit()
    db.refresh(new_role)

    return {
        "message": "Role created successfully.",
        "role": new_role
    }


# --------------------------------------------------
# GET ROLE BY ID
# --------------------------------------------------

@router.get("/{role_id}")
def get_role(
    role_id: int,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("role.view")
    )
):

    role = db.query(Role).filter(
        Role.id == role_id
    ).first()

    if not role:
        raise HTTPException(
            status_code=404,
            detail="Role not found."
        )

    return role


# --------------------------------------------------
# UPDATE ROLE DETAILS
# --------------------------------------------------

@router.patch("/{role_id}")
def update_role(
    role_id: int,
    role_data: RoleUpdate,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("role.update")
    )
):

    role = db.query(Role).filter(
        Role.id == role_id
    ).first()

    if not role:
        raise HTTPException(
            status_code=404,
            detail="Role not found."
        )

    if role.name == "Super Admin":
        raise HTTPException(
            status_code=403,
            detail="The Super Admin role cannot be modified."
        )

    update_data = role_data.model_dump(exclude_unset=True)

    if "name" in update_data:
        new_name = update_data["name"].strip()

        existing_role = db.query(Role).filter(
            Role.name.ilike(new_name),
            Role.id != role_id
        ).first()

        if existing_role:
            raise HTTPException(
                status_code=400,
                detail="Another role already uses this name."
            )

        role.name = new_name

    if "description" in update_data:
        role.description = update_data["description"]

    db.commit()
    db.refresh(role)

    return {
        "message": "Role updated successfully.",
        "role": role
    }


# --------------------------------------------------
# ASSIGN PERMISSIONS TO ROLE
# --------------------------------------------------

@router.put("/{role_id}/permissions")
def assign_permissions_to_role(
    role_id: int,
    permission_data: RolePermissionUpdate,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("permission.manage")
    )
):

    role = db.query(Role).filter(
        Role.id == role_id
    ).first()

    if not role:
        raise HTTPException(
            status_code=404,
            detail="Role not found."
        )

    if not role.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot modify permissions of an inactive role."
        )

    permissions = db.query(Permission).filter(
        Permission.id.in_(permission_data.permission_ids)
    ).all()

    requested_ids = set(permission_data.permission_ids)

    if {permission.id for permission in permissions} != requested_ids:
        raise HTTPException(
            status_code=404,
            detail="One or more permissions were not found."
        )

    role.permissions = permissions

    db.commit()
    db.refresh(role)

    return {
        "message": "Permissions assigned successfully.",
        "role": role.name,
        "permissions": [
            permission.name
            for permission in role.permissions
        ]
    }


# --------------------------------------------------
# ASSIGN ROLES TO EMPLOYEE
# --------------------------------------------------

@router.put("/employees/{employee_id}")
def assign_roles_to_employee(
    request: Request,
    employee_id: int,
    role_data: RoleAssignmentRequest,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("role.assign")
    )
):

    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if not employee:
        raise HTTPException(
            status_code=404,
            detail="Employee not found."
        )

    roles = db.query(Role).filter(
        Role.id.in_(role_data.role_ids),
        Role.is_active.is_(True)
    ).all()

    requested_ids = set(role_data.role_ids)

    if {role.id for role in roles} != requested_ids:
        raise HTTPException(
            status_code=400,
            detail="One or more roles do not exist or are inactive."
        )

    # Protect the final active Super Admin
    if employee.id == current_employee.id:
        current_super_admin = any(
            role.name == "Super Admin" and role.is_active
            for role in employee.roles
        )

        if current_super_admin and not any(
            role.name == "Super Admin" for role in roles
        ):
            other_admins = db.query(Employee).join(
                Employee.roles
            ).filter(
                Employee.is_active.is_(True),
                Role.name == "Super Admin",
                Employee.id != employee.id
            ).count()

            if other_admins == 0:
                raise HTTPException(
                    status_code=400,
                    detail="You cannot remove the last active Super Admin."
                )

    # Capture previous roles for audit logging
    old_role_names = [role.name for role in employee.roles]

    employee.roles = roles

    # Capture new roles for audit logging
    new_role_names = [role.name for role in employee.roles]

    # Record audit log for role assignment
    write_audit_log(
        db=db,
        action="employee.role_assign",
        entity_type="employee",
        entity_id=str(employee.id),
        employee_id=current_employee.id,
        old_values={
            "roles": old_role_names,
        },
        new_values={
            "roles": new_role_names,
            "assigned_by_employee_id": current_employee.employee_id,
            "assigned_by_email": current_employee.email,
        },
        ip_address=request.client.host if request.client else None,
    )

    db.commit()
    db.refresh(employee)

    return {
        "message": "Employee roles updated successfully.",
        "employee_id": employee.employee_id,
        "assigned_roles": [
            role.name for role in employee.roles
        ]
    }


# --------------------------------------------------
# ACTIVATE ROLE
# --------------------------------------------------

@router.patch("/{role_id}/activate")
def activate_role(
    role_id: int,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("role.update")
    )
):

    role = db.query(Role).filter(
        Role.id == role_id
    ).first()

    if not role:
        raise HTTPException(
            status_code=404,
            detail="Role not found."
        )

    if role.is_active:
        raise HTTPException(
            status_code=400,
            detail="Role is already active."
        )

    role.is_active = True

    db.commit()
    db.refresh(role)

    return {
        "message": "Role activated successfully.",
        "role": role.name,
        "is_active": role.is_active
    }

# --------------------------------------------------
# DEACTIVATE ROLE
# --------------------------------------------------

@router.patch("/{role_id}/deactivate")
def deactivate_role(
    role_id: int,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("role.update")
    )
):

    role = db.query(Role).filter(
        Role.id == role_id
    ).first()

    if not role:
        raise HTTPException(
            status_code=404,
            detail="Role not found."
        )

    if role.name == "Super Admin":
        raise HTTPException(
            status_code=403,
            detail="Super Admin cannot be deactivated."
        )

    if not role.is_active:
        raise HTTPException(
            status_code=400,
            detail="Role is already inactive."
        )

    role.is_active = False

    db.commit()

    return {
        "message": "Role deactivated successfully.",
        "role": role.name,
        "is_active": role.is_active
    }


# --------------------------------------------------
# DELETE ROLE
# --------------------------------------------------

@router.delete("/{role_id}")
def delete_role(
    role_id: int,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(
        require_permission("role.delete")
    )
):

    role = db.query(Role).filter(
        Role.id == role_id
    ).first()

    if not role:
        raise HTTPException(
            status_code=404,
            detail="Role not found."
        )

    if role.name == "Super Admin":
        raise HTTPException(
            status_code=403,
            detail="Super Admin cannot be deleted."
        )

    if role.employees:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete a role assigned to employees. Reassign those employees first."
        )

    db.delete(role)
    db.commit()

    return {
        "message": "Role deleted successfully."
    }