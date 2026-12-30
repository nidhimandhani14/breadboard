import atexit
import os
import tempfile
import uuid
from pathlib import Path

# Set before the app is imported, so tests never touch the real database or .env secret.
# Default: a temporary SQLite file, which is quick. Set TEST_DATABASE_URL to run the same
# tests on PostgreSQL. They then use a temporary schema of their own, never the real tables.
if pg_url := os.getenv("TEST_DATABASE_URL"):
    import psycopg

    schema = f"test_{uuid.uuid4().hex}"
    with psycopg.connect(pg_url, autocommit=True) as conn:
        conn.execute(f"CREATE SCHEMA {schema}")

    def _drop_schema():
        with psycopg.connect(pg_url, autocommit=True) as conn:
            conn.execute(f"DROP SCHEMA {schema} CASCADE")

    atexit.register(_drop_schema)
    test_url = f"{pg_url}{'&' if '?' in pg_url else '?'}options=-csearch_path%3D{schema}"
else:
    _tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    test_url = f"sqlite:///{(Path(_tmp.name) / 'test.db').as_posix()}"

os.environ["DATABASE_URL"]    = test_url
os.environ["SECRET_KEY"]      = "test-only-secret-key-that-is-long-enough"
os.environ["ALLOWED_ORIGINS"] = "https://allowed.example"

import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel

import auth
from database import engine
from main import app

PASSWORD = "secret123"

# Cheaper password hashing, in tests only, to keep them quick
auth.pwd_context.update(bcrypt__rounds=4)


@pytest.fixture
def client():
    """The app with an empty database and no remembered failed logins."""
    SQLModel.metadata.drop_all(engine)
    auth._failed_logins.clear()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def login(client):
    """login("a@x.com") creates that user and returns their auth headers."""
    def _login(email="nidhi@example.com"):
        r = client.post("/signup", json={"name": "Test", "email": email, "password": PASSWORD})
        assert r.status_code == 200, r.text
        r = client.post("/login", data={"username": email, "password": PASSWORD})
        return {"Authorization": f"Bearer {r.json()['access_token']}"}
    return _login
