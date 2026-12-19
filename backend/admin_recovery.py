"""One-time administrative recovery CLI script.

Recovers the EMP001 (Nashma Nadeer) employee account by:
  1. Verifying EMP001 exists in the database
  2. Verifying the Super Admin role exists and has all permissions
  3. Reactivating EMP001 and assigning the Super Admin role
  4. Setting a new password via interactive getpass input
  5. Recording the recovery in the audit log

All changes occur in a single database transaction. The script requires
explicit confirmation before execution and is safe against accidental
repeated execution.

No existing employee records (EMP001, EMP002, EMP003) are modified until
the user confirms. No passwords, tokens, or secrets are logged.

Run once only. Delete after successful execution.
"""

import getpass
import os
import sys

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.database.database import SessionLocal
from app.models.employee import Employee
from app.models.role import Role, Permission
from app.core.security import hash_password, verify_password
from app.core.audit import write_audit_log

# Target employee ID for recovery
TARGET_EMPLOYEE_ID = "EMP001"
# Target role for assignment
TARGET_ROLE_NAME = "Super Admin"
# Minimum password length matching EmployeeCreate schema policy
MIN_PASSWORD_LENGTH = 8


def _get_model_columns(model_class):
    """Return the set of column names for a SQLAlchemy model."""
    return {column.name for column in model_class.__table__.columns}


def _prompt_confirmation(prompt: str) -> bool:
    """Prompt the user for yes/no confirmation. Returns True only for 'yes'."""
    while True:
        answer = input(f"{prompt} (yes/no): ").strip().lower()
        if answer in ("yes", "y"):
            return True
        if answer in ("no", "n"):
            return False
        print("Please answer 'yes' or 'no'.")


def _prompt_password() -> str:
    """Prompt for a new password interactively using getpass."""
    while True:
        password = getpass.getpass("Enter new password: ")
        if len(password) >= MIN_PASSWORD_LENGTH:
            return password
        print(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")


def _prompt_confirm_password(first_password: str) -> bool:
    """Prompt for password confirmation. Returns True if it matches."""
    confirm = getpass.getpass("Confirm new password: ")
    if not confirm:
        print("Password confirmation is required.")
        return False
    if confirm != first_password:
        print("Password confirmation does not match.")
        return False
    return True


def _verify_super_admin_permissions(db, super_admin_role: Role) -> set[str]:
    """Verify Super Admin role has every permission in the database.

    Compares actual permission names, not just counts. Returns the set of
    permission names assigned to the role. Returns None if any permission
    is missing.
    """
    all_permissions = db.query(Permission).all()
    all_permission_names = {p.name for p in all_permissions}

    role_permission_names = {p.name for p in super_admin_role.permissions}

    missing = all_permission_names - role_permission_names
    if missing:
        print(
            f"ABORT: Super Admin role is missing {len(missing)} required "
            f"permission(s): {sorted(missing)}. "
            "Run seed_permissions.py and seed_role_permissions.py first."
        )
        return None

    if not role_permission_names:
        print(
            "ABORT: Super Admin role has no permissions assigned. "
            "Run seed_role_permissions.py first."
        )
        return None

    print(
        f"Super Admin role verified: {len(role_permission_names)} permissions "
        f"assigned ({len(all_permission_names)} total in database)."
    )
    return role_permission_names


def recover_employee(
    db: SessionLocal,
    employee_id: str,
    target_role_name: str,
    new_password: str,
) -> dict:
    """Core recovery logic for an employee account.

    Performs all changes in a single database transaction. Returns a dict
    with recovery details on success. Raises on failure (caller should
    roll back).

    Steps:
      1. Locate employee by employee_id
      2. Verify target role exists and is active
      3. Verify role has all permissions
      4. Hash the new password with Argon2
      5. Reactivate account, set employment_status to active
      6. Assign the target role
      7. Record audit log
      8. Verify state before commit
      9. Commit

    Parameters
    ----------
    db : SessionLocal
        Database session (caller manages commit/rollback).
    employee_id : str
        The employee_id of the account to recover.
    target_role_name : str
        The name of the role to assign (e.g., "Super Admin").
    new_password : str
        The plaintext password to hash and store.

    Returns
    -------
    dict
        Recovery details including employee_id, name, role, permissions.
    """
    # --- Locate employee ---
    emp = (
        db.query(Employee)
        .filter(Employee.employee_id == employee_id)
        .first()
    )
    if not emp:
        raise ValueError(f"Employee '{employee_id}' not found in the database.")

    # --- Capture previous state for audit ---
    previous_is_active = emp.is_active
    previous_employment_status = emp.employment_status
    previous_role_names = [role.name for role in emp.roles if role.is_active]

    # --- Safety: abort if already active with target role ---
    if emp.is_active and target_role_name in previous_role_names:
        raise ValueError(
            f"Employee '{employee_id}' is already active with the "
            f"'{target_role_name}' role."
        )

    # --- Verify Employee model fields ---
    employee_columns = _get_model_columns(Employee)
    required_fields = {
        "employee_id", "first_name", "last_name", "email",
        "phone", "password_hash", "employment_status", "is_active",
    }
    missing_fields = required_fields - employee_columns
    if missing_fields:
        raise ValueError(
            f"Employee model missing required fields: {missing_fields}"
        )

    # --- Locate target role ---
    target_role = (
        db.query(Role)
        .filter(Role.name == target_role_name, Role.is_active.is_(True))
        .first()
    )
    if not target_role:
        raise ValueError(
            f"The '{target_role_name}' role does not exist or is not active."
        )

    # --- Verify role has all permissions ---
    all_permissions = db.query(Permission).all()
    all_permission_names = {p.name for p in all_permissions}
    role_permission_names = {p.name for p in target_role.permissions}

    missing = all_permission_names - role_permission_names
    if missing:
        raise ValueError(
            f"Role '{target_role_name}' is missing {len(missing)} "
            f"permission(s): {sorted(missing)}"
        )
    if not role_permission_names:
        raise ValueError(
            f"Role '{target_role_name}' has no permissions assigned."
        )

    # --- Hash password ---
    password_hash = hash_password(new_password)

    # --- Verify hash before writes ---
    if not verify_password(new_password, password_hash):
        raise ValueError("Password hash verification failed.")
    if password_hash == new_password:
        raise ValueError("Password stored in plaintext.")

    # --- Apply changes ---
    emp.is_active = True
    emp.employment_status = "active"
    emp.roles = [target_role]
    emp.password_hash = password_hash

    # --- Record audit log ---
    write_audit_log(
        db=db,
        action="employee.admin_recovery",
        entity_type="employee",
        entity_id=str(emp.id),
        employee_id=None,
        old_values={
            "is_active": previous_is_active,
            "employment_status": previous_employment_status,
            "roles": previous_role_names,
        },
        new_values={
            "is_active": emp.is_active,
            "employment_status": emp.employment_status,
            "roles": [role.name for role in emp.roles if role.is_active],
            "recovery_type": "administrative_recovery",
            "recovered_employee_id": emp.employee_id,
        },
        ip_address=None,
    )

    # --- Flush and verify ---
    db.flush()

    if not emp.is_active:
        raise RuntimeError("Employee was not reactivated.")
    if emp.employment_status != "active":
        raise RuntimeError("Employment status was not set to active.")

    assigned_role_names = {role.name for role in emp.roles if role.is_active}
    if target_role_name not in assigned_role_names:
        raise RuntimeError(f"{target_role_name} role was not assigned.")

    if not verify_password(new_password, emp.password_hash):
        raise RuntimeError("Password hash verification failed after flush.")
    if emp.password_hash == new_password:
        raise RuntimeError("Password stored in plaintext.")

    return {
        "employee_id": emp.employee_id,
        "name": f"{emp.first_name} {emp.last_name}",
        "email": emp.email,
        "is_active": emp.is_active,
        "employment_status": emp.employment_status,
        "role": target_role_name,
        "permissions": len(role_permission_names),
    }


def recover_emp001() -> None:
    """CLI wrapper: recover EMP001 interactively."""
    db = SessionLocal()

    try:
        # --- Locate EMP001 ---
        emp = (
            db.query(Employee)
            .filter(Employee.employee_id == TARGET_EMPLOYEE_ID)
            .first()
        )

        if not emp:
            print(
                f"ABORT: Employee '{TARGET_EMPLOYEE_ID}' not found in the database."
            )
            return

        # --- Display current state ---
        current_roles = [role.name for role in emp.roles if role.is_active]
        print(f"\n=== Employee {TARGET_EMPLOYEE_ID} Current State ===")
        print(f"  Name: {emp.first_name} {emp.last_name}")
        print(f"  Email: {emp.email}")
        print(f"  Is Active: {emp.is_active}")
        print(f"  Employment Status: {emp.employment_status}")
        print(f"  Email Verified: {emp.email_verified}")
        print(f"  MFA Enabled: {emp.mfa_enabled}")
        print(f"  Current Roles: {current_roles if current_roles else 'None'}")

        # --- Verify target role exists ---
        super_admin_role = (
            db.query(Role)
            .filter(Role.name == TARGET_ROLE_NAME, Role.is_active.is_(True))
            .first()
        )
        if not super_admin_role:
            print(
                f"ABORT: The '{TARGET_ROLE_NAME}' role does not exist or is not active."
            )
            return

        # --- Verify Super Admin permissions ---
        expected_permission_names = _verify_super_admin_permissions(
            db, super_admin_role
        )
        if expected_permission_names is None:
            return

        # --- Safety: already recovered ---
        if emp.is_active and TARGET_ROLE_NAME in current_roles:
            print(
                f"ABORT: Employee '{TARGET_EMPLOYEE_ID}' is already active with "
                f"the '{TARGET_ROLE_NAME}' role. No recovery needed."
            )
            return

        # --- Confirmation ---
        print("\n=== Recovery Action Summary ===")
        print(f"  Employee: {TARGET_EMPLOYEE_ID} ({emp.first_name} {emp.last_name})")
        print(f"  Action: Reactivate account and assign '{TARGET_ROLE_NAME}' role")
        print(f"  New password: Will be set interactively (not displayed)")
        print()

        if not _prompt_confirmation(
            "Proceed with administrative recovery of EMP001?"
        ):
            print("Recovery cancelled by user.")
            return

        # --- Password ---
        print("\n--- Set New Password for EMP001 ---")
        print("Password policy: minimum 8 characters.")
        password = _prompt_password()
        if not _prompt_confirm_password(password):
            print("ABORT: Password confirmation failed.")
            return

        # --- Execute recovery ---
        result = recover_employee(
            db,
            employee_id=TARGET_EMPLOYEE_ID,
            target_role_name=TARGET_ROLE_NAME,
            new_password=password,
        )

        # --- Commit ---
        db.commit()

        # --- Report ---
        print("\n=== EMP001 Recovery Complete ===")
        print(f"  Employee ID: {result['employee_id']}")
        print(f"  Name: {result['name']}")
        print(f"  Is Active: {result['is_active']}")
        print(f"  Employment Status: {result['employment_status']}")
        print(f"  Role: {result['role']}")
        print(f"  Permissions: {result['permissions']}")
        print("\nSECURITY REMINDERS:")
        print("- Log in with the new password you just set.")
        print("- Enable MFA via /auth/mfa/setup.")
        print("- Delete this recovery script after use.")
        print("- Do not share this script or its output.")

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print("ERROR: This script does not accept command-line arguments.")
        print("Run it without arguments to proceed interactively.")
        sys.exit(1)

    recover_emp001()
