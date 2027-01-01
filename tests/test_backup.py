from pathlib import Path

import pytest
from sqlmodel import SQLModel

import auth
import backup
from conftest import PASSWORD, new_invite
from database import engine

EXPENSE = {"category": "Food", "amount": 0.1, "description": 'चाय, "special" ☕', "date": "2026-07-24"}


def empty_database():
    with engine.begin() as conn:
        for table in reversed(SQLModel.metadata.sorted_tables):
            conn.execute(table.delete())


def test_backup_and_restore(client, login, tmp_path):
    h = login("a@example.com")
    before = [client.post("/add-expense", json={**EXPENSE, "amount": a}, headers=h).json() for a in (0.1, 9999999.99)]
    code = new_invite()

    file = backup.save(engine, tmp_path)
    empty_database()
    assert client.get("/expenses", headers=h).status_code == 401
    assert backup.restore(engine, file) == {"user": 1, "expense": 2, "invite": 2}

    # Everything is back: the account, its expenses, and the unused invite
    r = client.post("/login", data={"username": "a@example.com", "password": PASSWORD})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/expenses", headers=h).json() == before
    r = client.post("/signup", json={"name": "B", "email": "b@example.com",
                                     "password": PASSWORD, "invite_code": code})
    assert r.status_code == 200
    # New rows don't clash with the restored ones
    assert client.post("/add-expense", json=EXPENSE, headers=h).status_code == 200


def test_restore_never_overwrites_data(client, login, tmp_path):
    login("a@example.com")
    file = backup.save(engine, tmp_path)
    with pytest.raises(SystemExit, match="already has data"):
        backup.restore(engine, file)


def test_backup_refuses_to_save_inside_the_project(client):
    with pytest.raises(SystemExit, match="outside the project"):
        backup.save(engine, Path(auth.__file__).parent / "backups")
