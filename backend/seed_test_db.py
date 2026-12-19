"""Run seed scripts against the test database (empireae_crm_test)."""

import sys

sys.path.insert(0, "C:\\Users\\nashm\\Downloads\\EMPIREAE_CRM\\backend")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.test_config import test_settings

# Create test engine and session
engine = create_engine(test_settings.DATABASE_URL)
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Patch app.database.database to use test session
import app.database.database as database_module
database_module.engine = engine
database_module.SessionLocal = TestSessionLocal
database_module.Base.metadata.create_all(bind=engine)

# Now import and run seed scripts (they'll use the patched SessionLocal)
from app.initial_data.seed_roles import seed_roles
from app.initial_data.seed_permissions import seed_permissions
from app.initial_data.seed_role_permissions import seed_role_permissions

print("Seeding roles...")
seed_roles()
print("Seeding permissions...")
seed_permissions()
print("Seeding role permissions...")
seed_role_permissions()
print("Test database seeding complete!")
