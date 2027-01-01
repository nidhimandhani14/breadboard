"""Expenses can't be in the future. "Today" means today in India, even though the server runs on UTC."""
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlmodel import Session

import models
from database import engine
from models import Expense, today_in_india

LUNCH = {"category": "Food", "amount": 120.5, "description": "Lunch"}


def utc(*time):
    return datetime(*time, tzinfo=timezone.utc)


@pytest.mark.parametrize("now,expected", [
    (utc(2026, 12, 31, 18, 29, 59), date(2026, 12, 31)),  # 11:59:59 PM in India
    (utc(2026, 12, 31, 18, 30),     date(2027, 1, 1)),    # midnight in India
    (utc(2026, 12, 31, 23, 59),     date(2027, 1, 1)),    # 5:29 AM, still yesterday in UTC
])
def test_today_changes_at_midnight_in_india(now, expected):
    assert today_in_india(now) == expected


def set_clock(monkeypatch, now):
    monkeypatch.setattr(models, "today_in_india", lambda: today_in_india(now))


def send_both(client, h, day):
    """Adds an expense on that day, and moves an old one to that day. Returns both status codes."""
    old = client.post("/add-expense", json={**LUNCH, "date": "2020-01-01"}, headers=h).json()
    return [client.post("/add-expense", json={**LUNCH, "date": day}, headers=h).status_code,
            client.put(f"/expense/{old['id']}", json={**LUNCH, "date": day}, headers=h).status_code]


def test_just_after_midnight_in_india(client, login, monkeypatch):
    h = login()
    set_clock(monkeypatch, utc(2026, 12, 31, 18, 29))  # 11:59 PM on 31 December
    assert send_both(client, h, "2026-12-31") == [200, 200]
    assert send_both(client, h, "2027-01-01") == [422, 422]
    set_clock(monkeypatch, utc(2026, 12, 31, 18, 31))  # 12:01 AM on 1 January
    assert send_both(client, h, "2027-01-01") == [200, 200]
    assert send_both(client, h, "2027-01-02") == [422, 422]
    assert send_both(client, h, "2027-05-08") == [422, 422]


def test_today_tomorrow_and_past_with_the_real_clock(client, login):
    h = login()
    today = today_in_india()
    assert send_both(client, h, str(today)) == [200, 200]
    assert send_both(client, h, str(today - timedelta(days=1))) == [200, 200]
    assert send_both(client, h, "2015-03-01") == [200, 200]
    assert send_both(client, h, str(today + timedelta(days=2))) == [422, 422]  # 2: safe at midnight


def test_error_message_is_simple(client, login):
    r = client.post("/add-expense", json={**LUNCH, "date": "2999-01-01"}, headers=login())
    assert r.json() == {"detail": "date: can't be in the future."}


def test_future_expenses_already_saved_are_kept(client, login):
    h = login()
    user_id = client.get("/me", headers=h).json()["id"]
    with Session(engine) as s:
        s.add(Expense(**{**LUNCH, "amount": 50}, date=date(2999, 1, 1), user_id=user_id))
        s.commit()
    [saved] = client.get("/expenses", headers=h).json()
    assert saved["date"] == "2999-01-01"
    url = f"/expense/{saved['id']}"
    assert client.put(url, json={**LUNCH, "date": "2999-01-01"}, headers=h).status_code == 422
    assert client.get("/expenses", headers=h).json() == [saved]  # a refused edit changes nothing
    assert client.put(url, json={**LUNCH, "date": "2020-01-01"}, headers=h).status_code == 200
