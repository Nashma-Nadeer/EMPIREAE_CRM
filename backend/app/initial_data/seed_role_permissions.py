from app.database.database import SessionLocal
from app.models.role import Role, Permission


ROLE_PERMISSIONS = {
    "Super Admin": "*",

    "Admin": [
        "employee.create",
        "employee.view",
        "employee.update",
        "employee.deactivate",
        "role.create",
        "role.view",
        "role.update",
        "role.delete",
        "role.assign",
        "permission.view",
        "permission.manage",
        "attendance.view_all",
        "attendance.manage",
        "session.view_all",
        "session.revoke_all",
        "mfa.setup",
        "mfa.verify",
        "mfa.disable",
        "password.reset_manage",
        "leave.view_all",
        "leave.approve",
        "customer.create",
        "customer.view",
        "customer.update",
        "customer.delete",
        "project.create",
        "project.view",
        "project.update",
        "project.delete",
        "task.create",
        "task.view",
        "task.update",
        "task.assign",
        "task.delete",
        "calendar.view",
        "calendar.manage",
        "chat.use",
        "notification.view",
        "ai.email.use",
        "ai.document.use",
        "ai.voice.use",
        "ai.meeting.use",
        "ai.phone.use",
        "ai.assistant.use",
        "analytics.view",
        "audit.view",
    ],

    "HR Manager": [
        "employee.create",
        "employee.view",
        "employee.update",
        "employee.deactivate",
        "attendance.view_all",
        "attendance.manage",
        "leave.view_all",
        "leave.approve",
        "calendar.view",
        "chat.use",
        "notification.view",
        "analytics.view",
        "session.view_own",
        "session.revoke_own",
        "mfa.setup",
        "mfa.verify",
    ],

    "Department Manager": [
        "employee.view",
        "employee.update",
        "attendance.view_all",
        "leave.view_all",
        "leave.approve",
        "task.create",
        "task.view",
        "task.update",
        "task.assign",
        "calendar.view",
        "calendar.manage",
        "chat.use",
        "notification.view",
        "ai.document.use",
        "ai.assistant.use",
        "analytics.view",
        "session.view_own",
        "session.revoke_own",
    ],

    "Team Leader": [
        "employee.view",
        "task.create",
        "task.view",
        "task.update",
        "task.assign",
        "calendar.view",
        "chat.use",
        "notification.view",
        "ai.document.use",
        "ai.assistant.use",
        "session.view_own",
        "session.revoke_own",
        "mfa.setup",
        "mfa.verify",
    ],

    "Employee": [
        "attendance.check_in",
        "attendance.check_out",
        "attendance.view_own",
        "leave.apply",
        "leave.view_own",
        "calendar.view",
        "chat.use",
        "notification.view",
        "ai.assistant.use",
        "session.view_own",
        "session.revoke_own",
        "password.reset_own",
        "mfa.setup",
        "mfa.verify",
    ],

    "Tester": [
        "project.view",
        "task.view",
        "task.update",
        "attendance.check_in",
        "attendance.check_out",
        "attendance.view_own",
        "leave.apply",
        "leave.view_own",
        "calendar.view",
        "chat.use",
        "notification.view",
        "ai.document.use",
        "ai.assistant.use",
        "session.view_own",
        "session.revoke_own",
        "mfa.setup",
        "mfa.verify",
    ],

    "Developer": [
        "project.view",
        "task.view",
        "task.update",
        "attendance.check_in",
        "attendance.check_out",
        "attendance.view_own",
        "leave.apply",
        "leave.view_own",
        "calendar.view",
        "chat.use",
        "notification.view",
        "ai.document.use",
        "ai.assistant.use",
        "session.view_own",
        "session.revoke_own",
        "mfa.setup",
        "mfa.verify",
    ],
}


def seed_role_permissions():
    db = SessionLocal()

    try:
        roles = db.query(Role).all()
        permissions = db.query(Permission).all()

        permission_lookup = {
            permission.name: permission
            for permission in permissions
        }

        for role_name, permission_names in ROLE_PERMISSIONS.items():

            role = db.query(Role).filter(
                Role.name == role_name
            ).first()

            if not role:
                print(f"Role not found: {role_name}")
                continue

            if permission_names == "*":
                role.permissions = permissions
            else:
                missing = [
                    name for name in permission_names
                    if name not in permission_lookup
                ]

                if missing:
                    raise ValueError(
                        f"Missing permissions for {role_name}: {missing}"
                    )

                role.permissions = [
                    permission_lookup[name]
                    for name in permission_names
                ]

            print(f"Permissions assigned to: {role_name}")

        db.commit()
        print("\nAll role permissions assigned successfully!")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_role_permissions()
