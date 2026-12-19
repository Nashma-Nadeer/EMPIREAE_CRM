"""Tests for admin_recovery.py core logic.

These tests use isolated test employees (never EMP001, EMP002, or EMP003)
and wrap all operations in transactions that roll back, so no data persists.
Test employee IDs start with "EMP-TEST-REC-" to avoid collisions.
"""

import pytest
import time

from app.models.employee import Employee
from app.models.role import Role
from app.models.refresh_token import RefreshToken
from app.models.login_history import LoginHistory
from app.models.audit_log import AuditLog
from app.core.security import hash_password, verify_password
from admin_recovery import recover_employee


# Prefix for all test employee IDs
TEST_EMP_PREFIX = "EMP-TEST-REC-"
_TEST_RUN_ID = int(time.time() * 1000)  # Unique per test run


def _unique_email(suffix, base):
    """Generate a unique email for each test run."""
    return f"{base}+{_TEST_RUN_ID}{suffix}@test.example"


def _create_and_commit_employee(db, suffix, first_name, last_name, base_email, roles=None):
    """Create, commit, and return a test employee."""
    emp = Employee(
        employee_id=f"{TEST_EMP_PREFIX}{suffix}",
        first_name=first_name,
        last_name=last_name,
        email=f"{base_email}+{_TEST_RUN_ID}{suffix}@test.example",
        password_hash=hash_password("OldPassword123!"),
        employment_status="inactive",
        is_active=False,
    )
    db.add(emp)
    db.flush()
    if roles:
        emp.roles = roles
    db.commit()
    db.refresh(emp)
    return emp


def _cleanup_test_employee(db, emp):
    """Delete a test employee and all related data."""
    emp_id = emp.id
    db.query(RefreshToken).filter(RefreshToken.employee_id == emp_id).delete()
    db.query(LoginHistory).filter(LoginHistory.employee_id == emp_id).delete()
    db.query(AuditLog).filter(AuditLog.employee_id == emp_id).delete()
    db.query(AuditLog).filter(AuditLog.entity_id == str(emp_id)).delete()
    db.delete(emp)
    db.commit()


def test_successful_recovery(db_session):
    """Test that recover_employee reactivates and assigns Super Admin role."""
    db = db_session

    super_admin_role = (
        db.query(Role).filter(Role.name == "Super Admin").first()
    )
    assert super_admin_role is not None

    emp = Employee(
        employee_id=f"{TEST_EMP_PREFIX}001",
        first_name="Recovery",
        last_name="User",
        email=f"recovery-user+{int(time.time() * 1000)}@test.example",
        password_hash=hash_password("OldPassword123!"),
        employment_status="inactive",
        is_active=False,
    )
    db.add(emp)
    db.commit()
    db.refresh(emp)

    result = recover_employee(
        db,
        employee_id=emp.employee_id,
        target_role_name="Super Admin",
        new_password="NewSecurePass123!",
    )

    # Verify result
    assert result["employee_id"] == emp.employee_id
    assert result["is_active"] is True
    assert result["employment_status"] == "active"
    assert result["role"] == "Super Admin"
    assert result["permissions"] > 0

    # Verify in database
    db.refresh(emp)
    assert emp.is_active is True
    assert emp.employment_status == "active"
    role_names = [r.name for r in emp.roles if r.is_active]
    assert "Super Admin" in role_names

    # Verify password hash
    assert verify_password("NewSecurePass123!", emp.password_hash)
    assert emp.password_hash != "NewSecurePass123!"

    # Verify audit log entry
    audit_entries = (
        db.query(AuditLog)
        .filter(AuditLog.entity_id == str(emp.id))
        .all()
    )
    role_assign_entries = [
        e for e in audit_entries if e.action == "employee.admin_recovery"
    ]
    assert len(role_assign_entries) == 1
    entry = role_assign_entries[0]
    assert entry.old_values["is_active"] is False
    assert entry.old_values["employment_status"] == "inactive"
    assert entry.new_values["is_active"] is True
    assert entry.new_values["employment_status"] == "active"
    assert "Super Admin" in entry.new_values["roles"]
    assert entry.new_values["recovery_type"] == "administrative_recovery"


def test_recovery_already_active_with_role_raises(db_session):
    """Test that recovering an already-active employee with the role raises."""
    db = db_session

    super_admin_role = (
        db.query(Role).filter(Role.name == "Super Admin").first()
    )

    emp = Employee(
        employee_id=f"{TEST_EMP_PREFIX}002",
        first_name="Already",
        last_name="Active",
        email=f"already-active+{int(time.time() * 1000)}@test.example",
        password_hash=hash_password("OldPassword123!"),
        employment_status="active",
        is_active=True,
    )
    db.add(emp)
    db.flush()
    emp.roles = [super_admin_role]
    db.commit()

    try:
        recover_employee(
            db,
            employee_id=emp.employee_id,
            target_role_name="Super Admin",
            new_password="NewSecurePass123!",
        )
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "already active" in str(e).lower()


def test_nonexistent_employee_raises(db_session):
    """Test that recovering a non-existent employee raises ValueError."""
    db = db_session

    try:
        recover_employee(
            db,
            employee_id="EMP-NONEXISTENT",
            target_role_name="Super Admin",
            new_password="NewSecurePass123!",
        )
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "not found" in str(e).lower()


def test_invalid_role_raises(db_session):
    """Test that recovering with a non-existent role raises ValueError."""
    db = db_session

    emp = Employee(
        employee_id=f"{TEST_EMP_PREFIX}003",
        first_name="Invalid",
        last_name="Role",
        email=f"invalid-role+{int(time.time() * 1000)}@test.example",
        password_hash=hash_password("OldPassword123!"),
        employment_status="inactive",
        is_active=False,
    )
    db.add(emp)
    db.commit()
    db.refresh(emp)

    try:
        recover_employee(
            db,
            employee_id=emp.employee_id,
            target_role_name="NonExistentRole",
            new_password="NewSecurePass123!",
        )
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "does not exist" in str(e).lower() or "not found" in str(e).lower()


def test_transaction_rollback_on_failure(db_session):
    """Test that a failure rolls back both role change and audit entry."""
    db = db_session

    emp = Employee(
        employee_id=f"{TEST_EMP_PREFIX}004",
        first_name="Rollback",
        last_name="User",
        email=f"rollback-user+{int(time.time() * 1000)}@test.example",
        password_hash=hash_password("OldPassword123!"),
        employment_status="inactive",
        is_active=False,
    )
    db.add(emp)
    db.commit()
    db.refresh(emp)

    emp_id = emp.id

    # Attempt recovery with invalid role - should fail and roll back
    try:
        recover_employee(
            db,
            employee_id=emp.employee_id,
            target_role_name="NonExistentRole",
            new_password="NewSecurePass123!",
        )
        assert False, "Should have raised ValueError"
    except ValueError:
        pass

    # Verify no changes persisted
    db.refresh(emp)
    assert emp.is_active is False
    assert emp.employment_status == "inactive"
    assert len(emp.roles) == 0

    # Verify no audit entry
    audit_entries = (
        db.query(AuditLog)
        .filter(AuditLog.entity_id == str(emp_id))
        .all()
    )
    assert len(audit_entries) == 0


def test_password_hash_is_valid(db_session):
    """Test that the recovered employee's password hash is valid Argon2."""
    db = db_session

    super_admin_role = (
        db.query(Role).filter(Role.name == "Super Admin").first()
    )

    emp = Employee(
        employee_id=f"{TEST_EMP_PREFIX}005",
        first_name="Hash",
        last_name="Test",
        email=f"hash-test+{int(time.time() * 1000)}@test.example",
        password_hash=hash_password("OldPassword123!"),
        employment_status="inactive",
        is_active=False,
    )
    db.add(emp)
    db.flush()
    emp.roles = [super_admin_role]
    db.commit()
    db.refresh(emp)

    new_password = "HashTestPass123!"
    recover_employee(
        db,
        employee_id=emp.employee_id,
        target_role_name="Super Admin",
        new_password=new_password,
    )

    # Verify hash in DB
    db.refresh(emp)
    assert verify_password(new_password, emp.password_hash)
    assert emp.password_hash != new_password
    assert emp.password_hash.startswith("$argon2")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
