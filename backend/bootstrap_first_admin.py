"""One-time bootstrap script to create the first Super Admin employee.

This script is intended to be run exactly once against an empty database
to create the initial administrator account. It is not exposed as a public
API endpoint and should be deleted after successful execution.

No command-line arguments are accepted for credentials. All input is
collected interactively via getpass/stdin.
"""

import getpass
import os
import sys

# Ensure the backend directory is on the path so app modules can be imported
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.database.database import SessionLocal
from app.models.employee import Employee
from app.models.role import Role, Permission
from app.core.security import hash_password, verify_password
from app.core.audit import write_audit_log


# Minimum password length matching EmployeeCreate schema policy
MIN_PASSWORD_LENGTH = 8


def _get_model_columns(model_class):
    """Return the set of column names for a SQLAlchemy model."""
    return {column.name for column in model_class.__table__.columns}


def _prompt_non_empty(prompt: str) -> str:
    """Prompt the user for a non-empty value."""
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("This field is required. Please try again.")


def _prompt_password() -> str:
    """Prompt for a password interactively using getpass."""
    while True:
        password = getpass.getpass("Enter password: ")
        if len(password) >= MIN_PASSWORD_LENGTH:
            return password
        print(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")


def _prompt_confirm_password(first_password: str) -> bool:
    """Prompt for password confirmation. Returns True if it matches."""
    confirm = getpass.getpass("Confirm password: ")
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
    permission names assigned to the role. Raises SystemExit (abort) if any
    permission is missing.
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
        sys.exit(1)

    if not role_permission_names:
        print(
            "ABORT: Super Admin role has no permissions assigned. "
            "Run seed_role_permissions.py first."
        )
        sys.exit(1)

    print(
        f"Super Admin role verified: {len(role_permission_names)} permissions "
        f"assigned ({len(all_permission_names)} total in database)."
    )
    return role_permission_names


def bootstrap() -> None:
    """Create the first Super Admin employee in a single transaction.

    All verification checks run before db.commit(). On any failure before
    commit, db.rollback() rolls back the complete transaction.
    """
    db = SessionLocal()

    try:
        # ================================================================
        # PHASE 1: All read-only verifications (before any writes)
        # ================================================================

        # --- Safety: abort if any employee already exists ---
        existing_employee = db.query(Employee).first()
        if existing_employee:
            print(
                "ABORT: An employee already exists "
                f"(ID: {existing_employee.employee_id}). "
                "The first Super Admin can only be created on an empty employee table."
            )
            return

        # --- Verify Super Admin role exists and is active ---
        super_admin_role = (
            db.query(Role)
            .filter(Role.name == "Super Admin", Role.is_active.is_(True))
            .first()
        )
        if not super_admin_role:
            print(
                "ABORT: The 'Super Admin' role does not exist or is not active. "
                "Run the role/permission seed scripts first."
            )
            return

        # --- Verify Super Admin role has every permission (compare names) ---
        expected_permission_names = _verify_super_admin_permissions(
            db, super_admin_role
        )

        # --- Collect employee information interactively ---
        print("\n--- First Super Admin Creation ---\n")

        employee_id = _prompt_non_empty("Employee ID (e.g., EMP-0001): ")
        first_name = _prompt_non_empty("First name: ")
        last_name = _prompt_non_empty("Last name: ")
        email = _prompt_non_empty("Email address: ")
        phone = input("Phone number (optional): ").strip() or None

        # --- Verify Employee model fields exist before using them ---
        employee_columns = _get_model_columns(Employee)
        required_fields = {
            "employee_id",
            "first_name",
            "last_name",
            "email",
            "phone",
            "password_hash",
            "employment_status",
            "is_active",
        }
        missing_fields = required_fields - employee_columns
        if missing_fields:
            print(
                f"ABORT: The Employee model is missing required fields: {missing_fields}"
            )
            return

        # --- Validate uniqueness of employee ID and email ---
        existing_by_id = (
            db.query(Employee)
            .filter(Employee.employee_id == employee_id)
            .first()
        )
        if existing_by_id:
            print(f"ABORT: Employee ID '{employee_id}' is already in use.")
            return

        existing_by_email = (
            db.query(Employee)
            .filter(Employee.email == email)
            .first()
        )
        if existing_by_email:
            print(f"ABORT: Email '{email}' is already registered.")
            return

        # --- Collect password interactively (never via CLI args) ---
        print("\nPassword policy: minimum 8 characters.")
        password = _prompt_password()
        if not _prompt_confirm_password(password):
            print("ABORT: Password confirmation failed.")
            return

        # --- Hash the password using the existing Argon2 function ---
        password_hash = hash_password(password)

        # --- Verify password hash before any database writes ---
        if not verify_password(password, password_hash):
            print("ABORT: Password hash verification failed (hash invalid).")
            return
        if password_hash == password:
            print("ABORT: Password hash equals plaintext (hashing failed).")
            return

        # ================================================================
        # PHASE 2: Database writes in a single transaction
        # ================================================================

        # --- Create the employee record ---
        new_employee = Employee(
            employee_id=employee_id,
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            password_hash=password_hash,
            employment_status="active",
            is_active=True,
        )

        db.add(new_employee)
        db.flush()

        # --- Assign the existing Super Admin role ---
        new_employee.roles = [super_admin_role]

        # --- Verify employee-role relationship is established in session ---
        assigned_role_names = {role.name for role in new_employee.roles}
        if "Super Admin" not in assigned_role_names:
            print("ABORT: Super Admin role was not assigned to the employee.")
            return

        # --- Record audit log (no sensitive data) ---
        write_audit_log(
            db=db,
            action="employee.bootstrap_create",
            entity_type="employee",
            entity_id=str(new_employee.id),
            employee_id=None,
            new_values={
                "employee_id": new_employee.employee_id,
                "role": "Super Admin",
            },
            ip_address=None,
        )

        # ================================================================
        # PHASE 3: Commit (single transaction boundary)
        # ================================================================

        db.commit()

        # ================================================================
        # PHASE 4: Post-commit reporting only (no verification needing rollback)
        # ================================================================

        print("\n--- First Super Admin Created Successfully ---")
        print(f"Employee ID: {new_employee.employee_id}")
        print(f"Name: {first_name} {last_name}")
        print(f"Role: Super Admin")
        print(f"Permissions: {len(expected_permission_names)}")
        print("\nSECURITY REMINDERS:")
        print("- Change this password on first login.")
        print("- Enable MFA via /auth/mfa/setup.")
        print("- Delete this bootstrap script after use.")
        print("- Do not share this script or its output.")

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    # No command-line arguments accepted for credentials
    if len(sys.argv) > 1:
        print("ERROR: This script does not accept command-line arguments.")
        print("Run it without arguments to provide information interactively.")
        sys.exit(1)

    bootstrap()
