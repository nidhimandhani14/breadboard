from decimal import Decimal

import pytest
from sqlmodel import Session, select

from database import engine
from models import Expense

GOOD = {"category": "Food", "amount": 120.5, "description": "Lunch", "date": "2026-07-24"}


def add(client, headers, **change):
    r = client.post("/add-expense", json={**GOOD, **change}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_add_list_edit_delete(client, login):
    h = login()
    exp = add(client, h)
    assert client.get("/expenses", headers=h).json() == [exp]

    r = client.put(f"/expense/{exp['id']}", json={**GOOD, "amount": 99, "description": "Dinner"}, headers=h)
    assert r.json() == {**exp, "amount": 99, "description": "Dinner"}

    assert client.delete(f"/expense/{exp['id']}", headers=h).status_code == 200
    assert client.get("/expenses", headers=h).json() == []


def test_month_filter(client, login):
    h = login()
    add(client, h, date="2026-06-30")
    first = add(client, h, date="2026-07-01")
    last  = add(client, h, date="2026-07-31")
    add(client, h, date="2026-08-01")
    leap  = add(client, h, date="2024-02-29")
    assert client.get("/expenses?month=2026-07", headers=h).json() == [first, last]
    assert client.get("/expenses?month=2024-02", headers=h).json() == [leap]
    assert client.get("/expenses?month=9999-12", headers=h).json() == []
    for bad in ("%25", "2026-13", "2026-00", "0000-01"):
        assert client.get(f"/expenses?month={bad}", headers=h).status_code == 422


def test_amounts_are_exact_and_sent_as_numbers(client, login):
    h = login()
    for amount in (0.1, 0.2, 9999999.99, 10.005):
        add(client, h, amount=amount)
    sent = [e["amount"] for e in client.get("/expenses", headers=h).json()]
    assert sent == [0.1, 0.2, 9999999.99, 10.01]
    assert all(isinstance(a, float) for a in sent)
    with Session(engine) as s:
        stored = [e.amount for e in s.exec(select(Expense).order_by(Expense.id))]
    assert stored[0] + stored[1] == Decimal("0.30")


def test_list_order_stays_the_same_after_an_edit(client, login):
    h = login()
    ids = [add(client, h)["id"] for _ in range(3)]
    client.put(f"/expense/{ids[0]}", json={**GOOD, "amount": 5}, headers=h)
    assert [e["id"] for e in client.get("/expenses", headers=h).json()] == ids


BAD = [
    {"amount": 0}, {"amount": -50}, {"amount": "abc"}, {"amount": None}, {"amount": 1e12},
    {"category": "Zzz"}, {"date": "banana"}, {"date": "2026-02-30"},
    {"description": "   "}, {"description": "x" * 201}, {"description": "a\0b"},
]

@pytest.mark.parametrize("change", BAD)
def test_bad_expenses_are_rejected(client, login, change):
    h = login()
    exp = add(client, h)
    for r in (
        client.post("/add-expense", json={**GOOD, **change}, headers=h),
        client.put(f"/expense/{exp['id']}", json={**GOOD, **change}, headers=h),
    ):
        assert r.status_code == 422
        assert isinstance(r.json()["detail"], str)
    assert client.get("/expenses", headers=h).json() == [exp]  # nothing changed


def test_nan_and_missing_fields_are_rejected(client, login):
    h = {**login(), "Content-Type": "application/json"}
    nan = '{"category":"Food","amount":NaN,"description":"x","date":"2026-07-24"}'
    assert client.post("/add-expense", content=nan, headers=h).status_code == 422
    assert client.post("/add-expense", json={"category": "Food"}, headers=h).status_code == 422


def test_client_cannot_choose_id_or_owner(client, login):
    h = login()
    first  = add(client, h)
    second = add(client, h, id=first["id"], user_id=999)
    assert second["id"] != first["id"]
    assert second["user_id"] == first["user_id"]


def test_users_cannot_touch_each_others_data(client, login):
    mine, other = login("a@example.com"), login("b@example.com")
    exp = add(client, mine)
    url = f"/expense/{exp['id']}"
    assert client.get("/expenses", headers=other).json() == []
    assert client.put(url, json={**GOOD, "amount": 1}, headers=other).status_code == 403
    assert client.delete(url, headers=other).status_code == 403
    assert client.get("/expenses", headers=mine).json() == [exp]


def test_missing_expense_is_404(client, login):
    h = login()
    assert client.put("/expense/12345", json=GOOD, headers=h).status_code == 404
    assert client.delete("/expense/12345", headers=h).status_code == 404
    assert client.delete("/expense/99999999999999999999", headers=h).status_code == 422


@pytest.mark.parametrize("method,url", [
    ("GET", "/me"), ("GET", "/expenses"), ("GET", "/anomalies"),
    ("POST", "/add-expense"), ("PUT", "/expense/1"), ("DELETE", "/expense/1"),
])
def test_login_is_required(client, method, url):
    assert client.request(method, url).status_code == 401


def test_anomalies_flag_a_big_spike_for_its_owner_only(client, login):
    mine, other = login("a@example.com"), login("b@example.com")
    for amount in (200, 250, 180, 220):
        add(client, mine, amount=amount)
        add(client, other, amount=amount)
    spike = add(client, mine, amount=9000)
    assert client.get("/anomalies", headers=mine).json() == {"anomaly_ids": [spike["id"]]}
    assert client.get("/anomalies", headers=other).json() == {"anomaly_ids": []}


def test_website_is_served_without_leaking_backend_files(client):
    assert "Breadboard" in client.get("/").text
    page = client.get("/auth.html")
    assert page.status_code == 200 and page.headers["cache-control"] == "no-cache"
    for path in ("/.env", "/backend/.env", "/../backend/.env", "/%2e%2e/backend/.env", "/expenses.db"):
        assert client.get(path).status_code == 404
