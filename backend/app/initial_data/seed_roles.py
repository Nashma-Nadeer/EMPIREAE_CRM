from app.database.database import SessionLocal
from app.models.role import Role

DEFAULT_ROLES = [
    {
        "name": "Super Admin",
        "description": "Full access to all CRM modules and settings."
    },
    {
        "name": "Admin",
        "description": "Administrative access to manage system configuration and users."
    },
    {
        "name": "HR Manager",
        "description": "Manages employees, attendance and leave."
    },
    {
        "name": "Department Manager",
        "description": "Manages department employees and operations."
    },
    {
        "name": "Team Leader",
        "description": "Leads a team and manages assigned tasks and members."
    },
    {
        "name": "Employee",
        "description": "General employee access."
    },
    {
        "name": "Tester",
        "description": "Accesses assigned projects and test cases."
    },
    {
        "name": "Developer",
        "description": "Accesses assigned projects and development tasks."
    }
]


def seed_roles():
    db = SessionLocal()

    try:
        for role_data in DEFAULT_ROLES:
            existing_role = db.query(Role).filter(
                Role.name == role_data["name"]
            ).first()

            if not existing_role:
                db.add(Role(**role_data))

        db.commit()
        print("Default roles inserted successfully!")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_roles()
