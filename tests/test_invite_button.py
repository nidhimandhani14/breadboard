"""The "Invite a Friend" button, which only the owner can use."""
import pytest
from sqlmodel import Session, select

import auth
from conftest import PASSWORD
from database import engine
from models import Invite


def count_invites():
    with Session(engine) as s:
        return len(s.exec(select(Invite)).all())


def sign_up(client, code):
    return client.post("/signup", json={"name": "Friend", "email": "friend@example.com",
                                        "password": PASSWORD, "invite_code": code}).status_code


def test_owner_creates_a_code_that_works_once(client, login):
    h = login("owner@example.com")
    assert client.get("/me", headers=h).json()["is_owner"] is True
    r = client.post("/invites", headers=h)
    assert r.status_code == 200 and r.json()["days"] == 7
    assert sign_up(client, r.json()["code"]) == 200
    assert sign_up(client, r.json()["code"]) == 400


def test_each_click_gives_a_new_code(client, login):
    h = login("owner@example.com")
    assert client.post("/invites", headers=h).json()["code"] != client.post("/invites", headers=h).json()["code"]


def test_other_users_are_refused(client, login):
    h = login("friend@example.com")
    before = count_invites()
    assert client.get("/me", headers=h).json()["is_owner"] is False
    assert client.post("/invites", headers=h).status_code == 403
    assert client.post("/invites").status_code == 401
    assert count_invites() == before


@pytest.mark.parametrize("owner", ["", "someone-else@example.com"])
def test_nobody_else_is_owner_if_the_setting_is_empty_or_different(client, login, monkeypatch, owner):
    monkeypatch.setattr(auth, "OWNER_EMAIL", owner)
    assert client.post("/invites", headers=login("owner@example.com")).status_code == 403
