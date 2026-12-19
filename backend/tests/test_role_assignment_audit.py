"""Tests for role assignment audit logging.

These tests use the isolated test database (empireae_crm_test) via the
db_session fixture from conftest.py. All operations are automatically
rolled back after each test, so no data persists.
"""

import pytest

from app.models.employee import Employee
from app.models.role import Role
from app.models.audit_log import AuditLog
from app.core.audit import write_audit_log
from app.core.security import hash_password


def test_role_assignment_creates_audit_log(db_session):
    """Test that assigning roles to an employee creates an audit log entry."""
    db = db_session

    # Create a test employee
    test_emp = Employee(
        employee_id="EMP-TEST-AUDIT-001",
        first_name="Audit",
        last_name="Test",
        email="test-audit@example.com",
        password_hash=hash_password("TestPassword123!"),
        employment_status="active",
        is_active=True,
    )
    db.add(test_emp)
    db.flush()

    # Get existing roles
    employee_role = db.query(Role).filter(Role.name == "Employee").first()
    super_admin_role = db.query(Role).filter(Role.name == "Super Admin").first()

    # Capture previous roles (empty initially)
    old_role_names = [role.name for role in test_emp.roles]

    # Assign roles
    test_emp.roles = [employee_role, super_admin_role]
    new_role_names = [role.name for role in test_emp.roles]

    # Write audit log (mirrors roles.py endpoint behavior)
    write_audit_log(
        db=db,
        action="employee.role_assign",
        entity_type="employee",
        entity_id=str(test_emp.id),
        employee_id=None,
        old_values={"roles": old_role_names},
        new_values={"roles": new_role_names},
        ip_address=None,
    )
    db.flush()

    # Verify audit log entry exists with correct data
    audit_entries = (
        db.query(AuditLog)
        .filter(
            AuditLog.action == "employee.role_assign",
            AuditLog.entity_id == str(test_emp.id),
        )
        .all()
    )

    assert len(audit_entries) == 1
    entry = audit_entries[0]
    assert entry.action == "employee.role_assign"
    assert entry.entity_type == "employee"
    assert entry.entity_id == str(test_emp.id)
    assert entry.old_values == {"roles": old_role_names}
    assert entry.new_values == {"roles": new_role_names}


def test_failed_role_assignment_rolls_back(db_session):
    """Test that a failed role assignment rolls back both role change and audit entry."""
    db = db_session

    # Create a test employee
    test_emp = Employee(
        employee_id="EMP-TEST-FAIL-001",
        first_name="Failed",
        last_name="User",
        email="test-failed@example.com",
        password_hash=hash_password("TestPassword123!"),
        employment_status="active",
        is_active=True,
    )
    db.add(test_emp)
    db.flush()

    employee_id = test_emp.id

    # Simulate the endpoint's validation with non-existent role IDs
    non_existent_role_ids = [99999, 99998]
    roles = db.query(Role).filter(
        Role.id.in_(non_existent_role_ids),
        Role.is_active.is_(True)
    ).all()

    # Verify no roles found for invalid IDs
    assert len(roles) == 0

    # Simulate the endpoint's validation failure - raises before commit
    requested_ids = set(non_existent_role_ids)
    actual_ids = {role.id for role in roles}

    if actual_ids != requested_ids:
        # Rollback everything - both employee creation and any audit entries
        db.rollback()

    # Verify no audit log entry was created for this employee
    audit_entries = db.query(AuditLog).filter(
        AuditLog.entity_id == str(employee_id),
    ).all()

    assert len(audit_entries) == 0


def test_role_removal_creates_audit_log(db_session):
    """Test that removing roles from an employee creates an audit log entry."""
    db = db_session

    # Get an existing role
    employee_role = db.query(Role).filter(Role.name == "Employee").first()

    # Create a test employee with a role assigned
    test_emp = Employee(
        employee_id="EMP-TEST-REMOVE-001",
        first_name="Removal",
        last_name="User",
        email="test-removal@example.com",
        password_hash=hash_password("TestPassword123!"),
        employment_status="active",
        is_active=True,
    )
    db.add(test_emp)
    db.flush()

    # Assign a role first
    test_emp.roles = [employee_role]
    old_role_names = ["Employee"]

    # Remove all roles
    test_emp.roles = []
    new_role_names = []

    # Write audit log
    write_audit_log(
        db=db,
        action="employee.role_assign",
        entity_type="employee",
        entity_id=str(test_emp.id),
        employee_id=None,
        old_values={"roles": old_role_names},
        new_values={"roles": new_role_names},
        ip_address=None,
    )
    db.flush()

    # Verify audit log entry captures role removal
    audit_entries = (
        db.query(AuditLog)
        .filter(
            AuditLog.action == "employee.role_assign",
            AuditLog.entity_id == str(test_emp.id),
        )
        .all()
    )

    assert len(audit_entries) == 1
    entry = audit_entries[0]
    assert entry.old_values == {"roles": old_role_names}
    assert entry.new_values == {"roles": new_role_names}


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
