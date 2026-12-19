"""Pytest configuration for Empireae CRM tests.

This module configures an isolated test database (empireae_crm_test) for
all automated tests. It enforces a safety check that aborts if the
configured database is not empireae_crm_test.

All tests must import SessionLocal and get_db from this module (or from
app.database.database after it has been patched by this conftest).
"""

import os
import sys

# Ensure the backend directory is on the path
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# ------------------------------------------------------------------
# Step 1: Import TestSettings — this triggers the safety check.
# If DB_NAME is not empireae_crm_test, an error is raised immediately.
# ------------------------------------------------------------------
from app.core.test_config import test_settings  # noqa: F401

# ------------------------------------------------------------------
# Step 2: Create test database engine and session.
# ------------------------------------------------------------------
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

test_engine = create_engine(
    test_settings.DATABASE_URL,
    pool_pre_ping=True,
)

TestSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)

# ------------------------------------------------------------------
# Step 3: Patch app.database.database so all app modules use the test DB.
# This must happen before app.main is imported.
# ------------------------------------------------------------------
import app.database.database as database_module

database_module.engine = test_engine
database_module.SessionLocal = TestSessionLocal

# ------------------------------------------------------------------
# Step 4: Import the app (now using the test database).
# ------------------------------------------------------------------
from app.main import app  # noqa: E402

# ------------------------------------------------------------------
# Step 5: Run Alembic migrations against the test database.
# ------------------------------------------------------------------
from alembic import command
from alembic.config import Config as AlembicConfig

alembic_cfg = AlembicConfig("alembic.ini")
# Escape % for configparser interpolation
test_db_url = test_settings.DATABASE_URL.render_as_string(hide_password=False).replace("%", "%%")
alembic_cfg.set_main_option("sqlalchemy.url", test_db_url)
command.upgrade(alembic_cfg, "head")

# ------------------------------------------------------------------
# Step 6: Pytest fixtures.
# ------------------------------------------------------------------
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="function")
def db_session():
    """Provide a transactional database session for each test.

    The session is rolled back after the test completes, ensuring
    no test data persists in the test database.
    """
    connection = test_engine.connect()
    transaction = connection.begin()
    session = TestSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture(scope="function")
def client(db_session):
    """Provide a TestClient that uses the test database session."""
    from app.database.database import get_db

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture(autouse=True, scope="session")
def _verify_test_database():
    """Autouse session-scoped fixture to verify test database safety.

    Runs once at the start of the test session to confirm we are
    connected to empireae_crm_test and not the development database.
    """
    from sqlalchemy import text

    with test_engine.connect() as conn:
        result = conn.execute(
            text("SELECT current_database()")
        ).scalar()
    if result != "empireae_crm_test":
        raise RuntimeError(
            f"Tests are connected to database '{result}', not 'empireae_crm_test'. "
            "Aborting to prevent accidental tests against the development database."
        )
    print(f"\n[conftest] Test database verified: {result}")
