import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import text

import database
from alembic import command
from conftest import ALEMBIC
from database import engine, make_engine


def test_neon_address_uses_the_right_driver():
    e = make_engine("postgresql://u:p@example.com/db?sslmode=require")
    assert e.dialect.driver == "psycopg"
    assert e.url.query["sslmode"] == "require"


@pytest.mark.parametrize("change,message", [
    ({"DATABASE_URL": ""}, "DATABASE_URL is missing"),
    ({"DATABASE_URL": "postgresql://u:p@dev-pooler.example.com/db",
      "DATABASE_URL_UNPOOLED": "postgresql://u:p@production.example.com/db"}, "different databases"),
])
def test_app_refuses_to_start_with_bad_database_settings(change, message):
    r = subprocess.run([sys.executable, "-c", "import config"], cwd=Path(database.__file__).parent,
                       env={**os.environ, **change}, capture_output=True, text=True)
    assert r.returncode != 0 and message in r.stderr


def test_migrations_match_the_models():
    """Fails if someone changes models.py without writing a migration."""
    command.check(ALEMBIC)


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="needs PostgreSQL")
def test_reconnects_after_the_database_drops_the_connection():
    """Neon closes connections when it sleeps. The next request must still work."""
    with engine.connect() as conn:
        pid = conn.execute(text("SELECT pg_backend_pid()")).scalar()
    other = make_engine(os.environ["DATABASE_URL"])
    with other.connect() as conn:
        conn.execute(text("SELECT pg_terminate_backend(:pid)"), {"pid": pid})
    other.dispose()
    with engine.connect() as conn:
        assert conn.execute(text("SELECT 1")).scalar() == 1
        assert conn.execute(text("SELECT pg_backend_pid()")).scalar() != pid
