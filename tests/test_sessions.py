"""Staying logged in: refresh tokens and logout."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt
from sqlmodel import Session, select

import auth
from conftest import PASSWORD
from database import engine
from models import LoginSession


@pytest.fixture
def tokens(client, login):
    login("a@example.com")
    return log_in(client)


def log_in(client):
    return client.post("/login", data={"username": "a@example.com", "password": PASSWORD}).json()


def refresh(client, token):
    return client.post("/refresh", json={"refresh_token": token})


def change_sessions(**values):
    with Session(engine) as s:
        for row in s.exec(select(LoginSession)):
            for name, value in values.items():
                setattr(row, name, value)
        s.commit()


def ago(**time):
    return datetime.now(timezone.utc) - timedelta(**time)


def test_access_token_lasts_30_minutes(client, tokens):
    expires = jwt.get_unverified_claims(tokens["access_token"])["exp"]
    assert 29 * 60 < expires - datetime.now(timezone.utc).timestamp() <= 30 * 60


def test_refresh_gives_working_tokens(client, tokens):
    r = refresh(client, tokens["refresh_token"])
    assert r.status_code == 200
    assert r.json()["refresh_token"] != tokens["refresh_token"]
    me = client.get("/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.json()["email"] == "a@example.com"
    assert refresh(client, r.json()["refresh_token"]).status_code == 200


def test_old_token_still_works_for_a_minute(client, tokens):
    """The phone lost the connection before the new token arrived."""
    refresh(client, tokens["refresh_token"])
    assert refresh(client, tokens["refresh_token"]).status_code == 200


def test_reusing_an_old_token_later_ends_the_login(client, tokens):
    new = refresh(client, tokens["refresh_token"]).json()["refresh_token"]
    change_sessions(replaced_at=ago(seconds=61))
    assert refresh(client, tokens["refresh_token"]).status_code == 401
    assert refresh(client, new).status_code == 401


def test_refresh_token_expires(client, tokens):
    change_sessions(expires_at=ago(seconds=1))
    assert refresh(client, tokens["refresh_token"]).status_code == 401


def test_logout_cancels_only_this_device(client, tokens):
    phone = log_in(client)
    assert client.post("/logout", json={"refresh_token": tokens["refresh_token"]}).status_code == 200
    assert refresh(client, tokens["refresh_token"]).status_code == 401
    assert refresh(client, phone["refresh_token"]).status_code == 200


def test_made_up_tokens_are_refused(client, tokens):
    for bad in ("", "nonsense", tokens["access_token"][:200]):
        assert refresh(client, bad).status_code == 401
    # A refresh token is not an access token
    r = client.get("/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert r.status_code == 401


def test_refresh_tokens_are_stored_only_as_hashes(client, tokens):
    with Session(engine) as s:
        assert tokens["refresh_token"] not in [row.token_hash for row in s.exec(select(LoginSession))]


def test_two_refreshes_at_the_same_moment_both_work(client, tokens):
    with ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(lambda _: refresh(client, tokens["refresh_token"]).status_code, range(2)))
    assert replies == [200, 200]
