"""How the app behaves on Render."""
import os
import subprocess
import sys
from pathlib import Path

import auth
import main


def run_python(code, **env):
    r = subprocess.run([sys.executable, "-c", code], cwd=Path(auth.__file__).parent,
                       env={**os.environ, **env}, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_api_docs_are_hidden_online_only(client):
    assert client.get("/docs").status_code == 200
    code = """
from fastapi.testclient import TestClient
from main import app
print([TestClient(app).get(p).status_code for p in ("/docs", "/redoc", "/openapi.json", "/health")])
"""
    assert run_python(code, RENDER="true") == "[404, 404, 404, 200]"


def test_ml_libraries_load_only_when_needed():
    assert run_python("import sys, main; print('sklearn' in sys.modules, 'pandas' in sys.modules)") == "False False"


def wrong_login(client, **headers):
    return client.post("/login", data={"username": "a@example.com", "password": "wrong"},
                       headers={k.replace("_", "-"): v for k, v in headers.items()}).status_code


def test_visitors_cannot_dodge_the_limit_online(client, monkeypatch):
    monkeypatch.setattr(main, "ONLINE", True)
    for n in range(5):
        assert wrong_login(client, cf_connecting_ip="1.1.1.1", x_forwarded_for=f"9.9.9.{n}") == 401
    assert wrong_login(client, cf_connecting_ip="1.1.1.1", x_forwarded_for="9.9.9.99") == 429
    assert wrong_login(client, cf_connecting_ip="2.2.2.2") == 401  # other visitors are not blocked


def test_cloudflare_header_is_ignored_on_your_own_computer(client):
    for n in range(5):
        assert wrong_login(client, cf_connecting_ip=f"1.1.1.{n}") == 401
    assert wrong_login(client, cf_connecting_ip="1.1.1.99") == 429
