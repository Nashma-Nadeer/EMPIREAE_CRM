from app.database.database import SessionLocal
from app.models.role import Permission

DEFAULT_PERMISSIONS = [
    # Employee Management
    ("employee.create", "Create employee accounts"),
    ("employee.view", "View employee details"),
    ("employee.update", "Update employee details"),
    ("employee.deactivate", "Deactivate/reactivate employee accounts"),

    # Role Management
    ("role.create", "Create roles"),
    ("role.view", "View roles"),
    ("role.update", "Update roles"),
    ("role.delete", "Delete roles"),
    ("role.assign", "Assign roles to employees"),

    # Permission Management
    ("permission.view", "View permissions"),
    ("permission.manage", "Manage role permissions"),

    # Attendance Management
    ("attendance.check_in", "Check in to work"),
    ("attendance.check_out", "Check out from work"),
    ("attendance.view_own", "View own attendance"),
    ("attendance.view_all", "View all employee attendance"),
    ("attendance.manage", "Manage attendance records"),

    # Session Management
    ("session.view_own", "View own active sessions"),
    ("session.revoke_own", "Revoke own sessions"),
    ("session.view_all", "View all employee sessions"),
    ("session.revoke_all", "Revoke any employee session"),

    # MFA Management
    ("mfa.setup", "Set up multi-factor authentication"),
    ("mfa.verify", "Verify multi-factor authentication"),
    ("mfa.disable", "Disable multi-factor authentication"),

    # Password Reset
    ("password.reset_own", "Reset own password"),
    ("password.reset_manage", "Manage password resets for others"),

    # Leave Management
    ("leave.apply", "Apply for leave"),
    ("leave.view_own", "View own leave requests"),
    ("leave.view_all", "View all leave requests"),
    ("leave.approve", "Approve or reject leave requests"),

    # Customer and CRM Management
    ("customer.create", "Create customers"),
    ("customer.view", "View customers"),
    ("customer.update", "Update customer details"),
    ("customer.delete", "Delete customers"),

    # Project Management
    ("project.create", "Create projects"),
    ("project.view", "View projects"),
    ("project.update", "Update projects"),
    ("project.delete", "Delete projects"),

    # Task Management
    ("task.create", "Create tasks"),
    ("task.view", "View tasks"),
    ("task.update", "Update tasks"),
    ("task.assign", "Assign tasks"),
    ("task.delete", "Delete tasks"),

    # Calendar and Scheduling
    ("calendar.view", "View calendar"),
    ("calendar.manage", "Manage calendar events"),

    # Internal Chat and Notifications
    ("chat.use", "Use internal chat"),
    ("notification.view", "View notifications"),

    # AI Features
    ("ai.email.use", "Use AI email intelligence"),
    ("ai.document.use", "Use AI document intelligence"),
    ("ai.voice.use", "Use AI voice intelligence"),
    ("ai.meeting.use", "Use AI meeting intelligence"),
    ("ai.phone.use", "Use AI phone intelligence"),
    ("ai.assistant.use", "Use company AI assistant"),

    # Analytics and Reporting
    ("analytics.view", "View analytics and reports"),

    # Audit and Compliance
    ("audit.view", "View audit logs"),
]


def seed_permissions():
    db = SessionLocal()

    try:
        for name, description in DEFAULT_PERMISSIONS:
            existing = db.query(Permission).filter(
                Permission.name == name
            ).first()

            if not existing:
                db.add(
                    Permission(
                        name=name,
                        description=description
                    )
                )

        db.commit()
        print("Default permissions inserted successfully!")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_permissions()
