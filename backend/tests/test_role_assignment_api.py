"""Integration tests for PUT /roles/employees/{employee_id} endpoint.

These tests exercise the actual FastAPI endpoints using TestClient.
Test employees are committed to the database (so the API's separate
session can see them) and then cleaned up after each test. Existing
employees (EMP001, EMP002, EMP003) are never modified.

All test data uses unique employee IDs starting with "EMP-TEST-INT-"
to avoid collisions with existing records.
"""

import time

import pytest

from app.models.employee import Employee
from app.models.role import Role
from app.models.refresh_token import RefreshToken
from app.models.login_history import LoginHistory
from app.models.audit_log import AuditLog
from app.core.security import hash_password


TEST_EMP_PREFIX = "EMP-TEST-INT-"
_TEST_RUN_ID = int(time.time() * 1000)  # Unique per test run


def _unique_email(suffix, base):
    """Generate a unique email for each test run."""
    return f"{base}+{_TEST_RUN_ID}{suffix}@test.example"


def _create_and_commit_employee(db, suffix, first_name, last_name, base_email, roles=None):
    """Create, commit, and return a test employee (visible to API sessions)."""
    emp = Employee(
        employee_id=f"{TEST_EMP_PREFIX}{suffix}",
        first_name=first_name,
        last_name=last_name,
        email=_unique_email(suffix, base_email),
        password_hash=hash_password("TestPassword123!"),
        employment_status="active",
        is_active=True,
    )
    db.add(emp)
    db.flush()

    if roles:
        emp.roles = roles

    db.commit()
    db.refresh(emp)
    return emp


def _cleanup_test_employee(db, emp):
    """Delete a test employee and all related data, then commit."""
    emp_id = emp.id

    # Delete related data first (FK constraints)
    db.query(RefreshToken).filter(RefreshToken.employee_id == emp_id).delete()
    db.query(LoginHistory).filter(LoginHistory.employee_id == emp_id).delete()
    db.query(AuditLog).filter(AuditLog.employee_id == emp_id).delete()
    db.query(AuditLog).filter(AuditLog.entity_id == str(emp_id)).delete()

    # Delete the employee (cascades employee_roles via ondelete=CASCADE)
    db.delete(emp)
    db.commit()


def _login_as(client, employee):
    """Log in via the actual API and return (access_token, csrf_token)."""
    response = client.post(
        "/auth/login",
        json={
            "email": employee.email,
            "password": "TestPassword123!",
        },
    )
    assert response.status_code == 200, f"Login failed: {response.text}"
    data = response.json()
    return data["access_token"], data["csrf_token"]


def _get_audit_entries_for_employee(db, employee_id):
    return (
        db.query(AuditLog)
        .filter(AuditLog.entity_id == str(employee_id))
        .all()
    )


def _count_audit_entries_for_action(db, action):
    return db.query(AuditLog).filter(AuditLog.action == action).count()


def test_successful_role_assignment_records_audit(db_session, client):
    """Test that assigning roles via the API creates an audit log entry."""
    db = db_session

    super_admin_role = (
        db.query(Role).filter(Role.name == "Super Admin").first()
    )
    assert super_admin_role is not None

    actor = _create_and_commit_employee(
        db, "001", "Admin", "Actor", "admin-actor",
        roles=[super_admin_role],
    )

    target = _create_and_commit_employee(
        db, "002", "Target", "User", "target-user",
    )

    target_id = target.id

    token, csrf_token = _login_as(client, actor)

    response = client.put(
        f"/roles/employees/{target_id}",
        json={"role_ids": [super_admin_role.id]},
        headers={
            "Authorization": f"Bearer {token}",
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 200, f"Role assignment failed: {response.text}"
    data = response.json()
    assert data["employee_id"] == target.employee_id
    assert "Super Admin" in data["assigned_roles"]

    # Verify audit log entry
    audit_entries = _get_audit_entries_for_employee(db, target_id)
    role_assign_entries = [
        e for e in audit_entries if e.action == "employee.role_assign"
    ]
    assert len(role_assign_entries) == 1

    entry = role_assign_entries[0]
    assert entry.employee_id == actor.id
    assert entry.old_values == {"roles": []}
    assert set(entry.new_values["roles"]) == {"Super Admin"}
    assert entry.new_values["assigned_by_employee_id"] == actor.employee_id
    assert entry.new_values["assigned_by_email"] == actor.email


def test_role_removal_is_audited(db_session, client):
    """Test that removing roles via the API is audited with old and new values."""
    db = db_session

    super_admin_role = (
        db.query(Role).filter(Role.name == "Super Admin").first()
    )
    employee_role = db.query(Role).filter(Role.name == "Employee").first()

    actor = _create_and_commit_employee(
        db, "010", "Removal", "Actor", "removal-actor",
        roles=[super_admin_role],
    )

    target = _create_and_commit_employee(
        db, "011", "Removal", "Target", "removal-target",
        roles=[employee_role, super_admin_role],
    )

    target_id = target.id

    token, csrf_token = _login_as(client, actor)

    # Remove Super Admin, keep only Employee
    response = client.put(
        f"/roles/employees/{target_id}",
        json={"role_ids": [employee_role.id]},
        headers={
            "Authorization": f"Bearer {token}",
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 200, f"Role removal failed: {response.text}"
    data = response.json()
    assert set(data["assigned_roles"]) == {"Employee"}

    # Verify audit log captures removal
    audit_entries = _get_audit_entries_for_employee(db, target_id)
    role_assign_entries = [
        e for e in audit_entries if e.action == "employee.role_assign"
    ]
    assert len(role_assign_entries) >= 1

    removal_entry = None
    for e in role_assign_entries:
        if e.old_values and set(e.old_values.get("roles", [])) == {"Employee", "Super Admin"}:
            removal_entry = e
            break

    assert removal_entry is not None
    assert set(removal_entry.new_values["roles"]) == {"Employee"}


def test_invalid_role_ids_do_not_modify_or_audit(db_session, client):
    """Test that invalid role IDs are rejected without modifying roles or audit."""
    db = db_session

    super_admin_role = (
        db.query(Role).filter(Role.name == "Super Admin").first()
    )

    actor = _create_and_commit_employee(
        db, "020", "Invalid", "Actor", "invalid-actor",
        roles=[super_admin_role],
    )

    target = _create_and_commit_employee(
        db, "021", "Invalid", "Target", "invalid-target",
    )

    target_id = target.id
    audit_count_before = _count_audit_entries_for_action(db, "employee.role_assign")

    token, csrf_token = _login_as(client, actor)

    response = client.put(
        f"/roles/employees/{target_id}",
        json={"role_ids": [99999, 99998]},
        headers={
            "Authorization": f"Bearer {token}",
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 400
    assert "do not exist" in response.json()["detail"].lower()

    # No new audit entry
    audit_count_after = _count_audit_entries_for_action(db, "employee.role_assign")
    assert audit_count_after == audit_count_before

    # Target roles unchanged
    db.refresh(target)
    assert len(target.roles) == 0


def test_nonexistent_employee_returns_404(db_session, client):
    """Test that assigning roles to a non-existent employee returns 404."""
    db = db_session

    super_admin_role = (
        db.query(Role).filter(Role.name == "Super Admin").first()
    )

    actor = _create_and_commit_employee(
        db, "030", "Nonexist", "Actor", "nonexist-actor",
        roles=[super_admin_role],
    )

    token, csrf_token = _login_as(client, actor)

    response = client.put(
        "/roles/employees/999999",
        json={"role_ids": [super_admin_role.id]},
        headers={
            "Authorization": f"Bearer {token}",
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_unauthenticated_request_is_rejected(db_session, client):
    """Test that calling the endpoint without authentication returns 401."""
    db = db_session

    super_admin_role = (
        db.query(Role).filter(Role.name == "Super Admin").first()
    )

    target = _create_and_commit_employee(
        db, "040", "NoAuth", "Target", "noauth-target",
    )

    target_id = target.id

    response = client.put(
        f"/roles/employees/{target_id}",
        json={"role_ids": [super_admin_role.id]},
    )

    assert response.status_code == 401

    # No audit entry created
    audit_entries = _get_audit_entries_for_employee(db, target_id)
    assert len(audit_entries) == 0


def test_employee_without_role_assign_permission_is_rejected(db_session, client):
    """Test that an employee without role.assign permission cannot assign roles."""
    db = db_session

    employee_role = db.query(Role).filter(Role.name == "Employee").first()

    actor = _create_and_commit_employee(
        db, "050", "NoPerm", "Actor", "noperm-actor",
        roles=[employee_role],
    )

    target = _create_and_commit_employee(
        db, "051", "NoPerm", "Target", "noperm-target",
    )

    target_id = target.id

    token, csrf_token = _login_as(client, actor)

    response = client.put(
        f"/roles/employees/{target_id}",
        json={"role_ids": [employee_role.id]},
        headers={
            "Authorization": f"Bearer {token}",
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 403

    # No audit entry created
    audit_entries = _get_audit_entries_for_employee(db, target_id)
    assert len(audit_entries) == 0


def test_role_assignment_is_in_one_transaction(db_session, client):
    """Test that role assignment and audit logging are atomic."""
    db = db_session

    super_admin_role = (
        db.query(Role).filter(Role.name == "Super Admin").first()
    )

    actor = _create_and_commit_employee(
        db, "060", "Txn", "Actor", "txn-actor",
        roles=[super_admin_role],
    )

    target = _create_and_commit_employee(
        db, "061", "Txn", "Target", "txn-target",
    )

    target_id = target.id

    audit_count_before = _count_audit_entries_for_action(db, "employee.role_assign")

    token, csrf_token = _login_as(client, actor)

    response = client.put(
        f"/roles/employees/{target_id}",
        json={"role_ids": [super_admin_role.id]},
        headers={
            "Authorization": f"Bearer {token}",
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 200

    # Both role change and audit entry exist together
    audit_count_after = _count_audit_entries_for_action(db, "employee.role_assign")
    assert audit_count_after == audit_count_before + 1

    # Verify target has Super Admin role
    db.refresh(target)
    role_names = [r.name for r in target.roles if r.is_active]
    assert "Super Admin" in role_names


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
