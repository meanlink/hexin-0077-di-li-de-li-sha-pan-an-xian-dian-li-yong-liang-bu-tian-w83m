import os

os.environ.setdefault("DATABASE_URL", "postgresql://node@/hexin_test?host=/tmp&port=18099")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("PROJECT_ID", "hexin-test")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-at-least-32-characters-long")
os.environ.setdefault("SEED_DEMO", "false")

import pytest

from core.bootstrap import migrate
from core.db import transaction
from domain.seed import seed

RESET_TABLES = (
    "granule_movements", "fill_finishes", "idempotent_requests", "fill_projections",
    "fill_rounds", "model_fill_examples", "grain_stores", "model_banks", "jobs",
    "audit_events", "users",
)


@pytest.fixture(scope="session", autouse=True)
def _database():
    migrate()
    yield


@pytest.fixture()
def conn():
    with transaction() as connection:
        for table in RESET_TABLES:
            connection.execute(f"TRUNCATE TABLE {table} RESTART IDENTITY CASCADE")
        connection.execute(
            "INSERT INTO users(username,password,role) VALUES "
            "('admin','x','admin'),('operator','x','operator'),('viewer','x','viewer')"
        )
        seed(connection)
        yield connection


def restock(connection, code, amount):
    connection.execute(
        "UPDATE grain_stores SET available_g=available_g+%s WHERE code=%s", (amount, code),
    )
