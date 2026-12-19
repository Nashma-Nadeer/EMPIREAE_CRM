from app.database.database import SessionLocal
from app.models.employee import Employee
from app.models.role import Role


def assign_super_admin():
    db = SessionLocal()

    try:
        employee = db.query(Employee).filter(
            Employee.employee_id == "EMP002"
        ).first()

        if not employee:
            print("Employee EMP002 not found.")
            return

        if not employee.is_active:
            print("Employee account is inactive.")
            return

        super_admin = db.query(Role).filter(
            Role.name == "Super Admin"
        ).first()

        if not super_admin:
            print("Super Admin role not found.")
            return

        if super_admin not in employee.roles:
            employee.roles.append(super_admin)
            db.commit()
            print("Super Admin role assigned successfully!")
        else:
            print("Employee already has Super Admin role.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    assign_super_admin()