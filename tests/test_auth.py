import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from jose import jwt
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

import auth
import main
from database import engine
from conftest import new_invite
from models import Invite, User

PASSWORD = "secret123"
SIGNUP   = {"name": "Test", "email": "a@example.com", "password": PASSWORD}


def try_login(client, email="a@example.com", password=PASSWORD):
    return client.post("/login", data={"username": email, "password": password})


def signup(client, **change):
    body = {**SIGNUP, **change}
    if "invite_code" not in body:
        body["invite_code"] = new_invite()
    return client.post("/signup", json=body)


def make_token(secret, minutes=60):
    expires = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({"sub": "a@example.com", "exp": expires}, secret, algorithm="HS256")


def test_signup_login_and_me(client):
    assert signup(client).status_code == 200
    r = try_login(client)
    assert r.status_code == 200
    assert r.json()["name"] == "Test"
    me = client.get("/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.json()["email"] == "a@example.com"
    assert "password" not in me.json()


def test_password_is_stored_hashed(client):
    signup(client)
    with Session(engine) as s:
        stored = s.exec(select(User)).one().password
    assert stored != PASSWORD and stored.startswith("$2")


@pytest.mark.parametrize("change", [
    {"name": "  "}, {"name": "a\0b"}, {"email": "a\0@example.com"}, {"email": "notanemail"}, {"password": "12345"},
    {"password": "x" * 73}, {"password": "abc\0defg"},
])
def test_signup_rejects_bad_input(client, change):
    r = signup(client, **change)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)


def test_email_ignores_case(client):
    signup(client)
    assert signup(client, email="A@Example.com").status_code == 400
    assert try_login(client, "A@EXAMPLE.com").status_code == 200


def test_old_accounts_still_log_in(client):
    """Accounts made before Phase 1 may have capital letters in the email."""
    with Session(engine) as s:
        s.add(User(name="Old", email="Old@Example.com", password=auth.hash_password("abc")))
        s.commit()
    assert try_login(client, "Old@Example.com", "abc").status_code == 200
    assert try_login(client, "old@example.com", "abc").status_code == 200


def test_database_refuses_same_email_in_other_capitals(client):
    with Session(engine) as s:
        s.add(User(name="A", email="a@example.com", password="x"))
        s.add(User(name="B", email="A@Example.com", password="x"))
        with pytest.raises(IntegrityError):
            s.commit()


def test_two_signups_at_the_same_moment(client, monkeypatch):
    """Both pass the "is it taken?" check, so the database has to stop the second."""
    signup(client)
    monkeypatch.setattr(main, "find_user", lambda *_: None)
    assert signup(client).status_code == 400


def test_wrong_password_and_unknown_user(client):
    signup(client)
    assert try_login(client, password="wrong").status_code == 401
    assert try_login(client, password="nul\0byte").status_code == 401
    assert try_login(client, "nobody@example.com").status_code == 401
    assert try_login(client, "a\0@example.com").status_code == 401


def test_token_signed_with_another_secret_is_rejected(client):
    signup(client)
    forged = make_token("a-different-secret-made-up-for-this-test")
    assert client.get("/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    # The same token signed with the real secret works, so the secret is what matters
    good = make_token(auth.SECRET_KEY)
    assert client.get("/me", headers={"Authorization": f"Bearer {good}"}).status_code == 200


def test_expired_token_is_rejected(client):
    signup(client)
    old = make_token(auth.SECRET_KEY, minutes=-1)
    assert client.get("/me", headers={"Authorization": f"Bearer {old}"}).status_code == 401


def test_login_blocked_after_five_failures(client, monkeypatch):
    signup(client)
    for _ in range(5):
        assert try_login(client, password="wrong").status_code == 401
    assert try_login(client).status_code == 429               # even the right password waits
    assert try_login(client, "b@example.com").status_code == 401  # other accounts are not blocked

    later = auth.time.monotonic() + auth.FAILURE_WINDOW_SECONDS + 1
    monkeypatch.setattr(auth.time, "monotonic", lambda: later)
    assert try_login(client).status_code == 200


def test_successful_login_resets_the_counter(client):
    signup(client)
    for _ in range(4):
        try_login(client, password="wrong")
    assert try_login(client).status_code == 200
    assert try_login(client, password="wrong").status_code == 401
    assert try_login(client).status_code == 200


@pytest.mark.parametrize("secret", ["", "too-short"])
def test_app_refuses_to_start_without_a_strong_secret(secret):
    backend = Path(auth.__file__).parent
    r = subprocess.run([sys.executable, "-c", "import config"], cwd=backend,
                       env={**os.environ, "SECRET_KEY": secret}, capture_output=True, text=True)
    assert r.returncode != 0 and "SECRET_KEY" in r.stderr


def test_cors(client):
    def allowed(origin):
        return client.get("/", headers={"Origin": origin}).headers.get("access-control-allow-origin")
    assert allowed("http://127.0.0.1:5500") == "http://127.0.0.1:5500"
    assert allowed("http://localhost:8000") == "http://localhost:8000"
    assert allowed("https://allowed.example") == "https://allowed.example"
    assert allowed("https://evil.example") is None
    assert allowed("http://localhost.evil.example") is None


def test_invite_code_works_once(client):
    code = new_invite()
    assert signup(client, invite_code=code).status_code == 200
    r = signup(client, email="b@example.com", invite_code=code)
    assert r.status_code == 400 and "invite code" in r.json()["detail"]
    assert try_login(client, "b@example.com").status_code == 401  # no account was made


def test_invite_code_can_be_typed_loosely(client):
    assert signup(client, invite_code=f" {new_invite().lower().replace('-', ' ')} ").status_code == 200


def test_expired_wrong_and_missing_invite_codes(client):
    assert signup(client, invite_code=new_invite(days=-1)).status_code == 400
    for wrong in ("", "ABCD-EFGH-JKMN", "a\0b", "\u00e9"):
        assert signup(client, invite_code=wrong).status_code == 400
    auth._failures.clear()
    assert client.post("/signup", json=SIGNUP).status_code == 422


def test_failed_signup_does_not_waste_the_code(client):
    signup(client)
    code = new_invite()
    assert signup(client, invite_code=code).status_code == 400  # email already registered
    assert signup(client, email="b@example.com", invite_code=code).status_code == 200


def test_invite_code_is_stored_only_as_a_hash(client):
    code = new_invite()
    with Session(engine) as s:
        stored = s.exec(select(Invite)).one().code_hash
    assert len(stored) == 64 and code.replace("-", "") not in stored


def test_two_people_cannot_share_a_code_at_the_same_moment(client):
    code = new_invite()
    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(
            lambda n: signup(client, email=f"{n}@example.com", invite_code=code).status_code, range(5)))
    assert sorted(results) == [200, 400, 400, 400, 400]


def test_signup_blocked_after_five_wrong_codes(client):
    for _ in range(5):
        assert signup(client, invite_code="WRONG").status_code == 400
    assert signup(client).status_code == 429       # even a good code waits
    assert try_login(client).status_code == 401    # logging in is not blocked


def test_invite_command(client):
    r = subprocess.run([sys.executable, "invite.py", "--days", "3"], cwd=Path(auth.__file__).parent,
                       env=os.environ, capture_output=True, text=True)
    code = r.stdout.split("Invite code: ")[1].split()[0]
    assert signup(client, invite_code=code).status_code == 200
