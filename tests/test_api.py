import json
from pathlib import Path

import jwt
import pytest
from conftest import (
    LOPEZ,
    NAIR,
    PINECREST,
    SAMPLE_BALANCES,
    SEED_BALANCES,
    UNKNOWN,
    balances,
    row_counts,
)
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo
from psycopg_pool import ConnectionPool, PoolTimeout

from app.auth import make_token
from app.config import DATABASE_URL
from app.main import app

EXAMPLES = Path(__file__).parent.parent / "examples"
SAMPLE = json.loads((EXAMPLES / "sample_request.json").read_text())

# No "with": that would run the app's shutdown and close the shared pool.
client = TestClient(app)


def send(body, token=None, key="key-1"):
    headers = {"Authorization": f"Bearer {token or make_token(PINECREST)}", "Idempotency-Key": key}
    return client.post("/bulk-payments", json=body, headers=headers)


def one_payment(payer=PINECREST, **changes):
    payment = {"amount": "300", "payee_firm_uuid": NAIR, "description": "Referral fee"}
    return {"payer_firm_uuid": payer, "payments": [payment | changes]}


def assert_error(response, status, code):
    assert response.status_code == status
    assert response.json().keys() == {"error", "message"}
    assert response.json()["error"] == code


def assert_nothing_changed():
    assert balances() == SEED_BALANCES
    assert row_counts() == (0, 0)


def test_sample_and_replay():
    first = send(SAMPLE)
    assert first.status_code == 201
    assert first.json() == {"batch_id": 1, "payment_count": 3, "total_amount": "13251.25"}
    assert "Idempotent-Replayed" not in first.headers
    assert balances() == SAMPLE_BALANCES

    second = send(SAMPLE)
    assert second.status_code == 201
    assert second.json() == first.json()
    assert second.headers["Idempotent-Replayed"] == "true"
    assert balances() == SAMPLE_BALANCES


def test_same_amount_written_differently_is_a_replay():
    send(one_payment(amount="300"))
    response = send(one_payment(amount="300.00"))
    assert response.status_code == 201
    assert response.headers["Idempotent-Replayed"] == "true"


def test_upper_case_uuid_is_the_same_firm():
    assert send(one_payment(payee_firm_uuid=NAIR.upper())).status_code == 201


def test_missing_token():
    response = client.post("/bulk-payments", json=SAMPLE, headers={"Idempotency-Key": "key-1"})
    assert_error(response, 401, "unauthorized")
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert_nothing_changed()


@pytest.mark.parametrize(
    "token",
    [
        "garbage",
        make_token("not-a-uuid"),
        make_token(PINECREST, lifetime_seconds=-10),
        jwt.encode({"sub": PINECREST, "exp": 9999999999}, "x" * 32, algorithm="HS256"),
        jwt.encode({"sub": PINECREST, "exp": 9999999999}, None, algorithm="none"),
    ],
    ids=["garbage", "not-a-uuid", "expired", "wrong-secret", "alg-none"],
)
def test_bad_token(token):
    assert_error(send(SAMPLE, token=token), 401, "unauthorized")
    assert_nothing_changed()


def test_upper_case_uuid_in_token():
    assert send(SAMPLE, token=make_token(PINECREST.upper())).status_code == 201


def test_missing_token_is_reported_before_bad_fields():
    assert_error(client.post("/bulk-payments", json={}), 401, "unauthorized")


def test_token_of_another_firm():
    assert_error(send(SAMPLE, token=make_token(LOPEZ)), 403, "forbidden")
    assert_nothing_changed()


@pytest.mark.parametrize(
    "body",
    [
        one_payment(amount=300),
        one_payment(amount="1.234"),
        one_payment(amount="-5"),
        one_payment(amount="0"),
        one_payment(payee_firm_uuid="not-a-uuid"),
        one_payment(description="a\x00b"),
        one_payment(description="a" * 501),
        one_payment(description="\ud800"),  # half of an emoji, not valid text
        one_payment(currency="USD"),
        {"payer_firm_uuid": PINECREST, "payments": []},
        {"payer_firm_uuid": PINECREST, "payments": one_payment()["payments"] * 1001},
        {"payments": one_payment()["payments"]},
    ],
)
def test_invalid_body(body):
    # json.dumps writes "\ud800" as an escape, the way a client would send it.
    headers = {
        "Authorization": f"Bearer {make_token(PINECREST)}",
        "Idempotency-Key": "key-1",
        "Content-Type": "application/json",
    }
    response = client.post("/bulk-payments", content=json.dumps(body), headers=headers)
    assert_error(response, 400, "invalid_request")
    assert_nothing_changed()


@pytest.mark.parametrize("content", [b"{", b'{"a": "\xff"}'], ids=["cut-off", "bad-utf8"])
def test_unreadable_body(content):
    headers = {"Authorization": f"Bearer {make_token(PINECREST)}", "Idempotency-Key": "key-1"}
    headers["Content-Type"] = "application/json"
    response = client.post("/bulk-payments", content=content, headers=headers)
    assert_error(response, 400, "invalid_request")


@pytest.mark.parametrize("key", [None, "", "k" * 256])
def test_bad_idempotency_key(key):
    headers = {"Authorization": f"Bearer {make_token(PINECREST)}"}
    if key is not None:
        headers["Idempotency-Key"] = key
    response = client.post("/bulk-payments", json=SAMPLE, headers=headers)
    assert_error(response, 400, "invalid_request")
    assert_nothing_changed()


def test_unknown_payee():
    assert_error(send(one_payment(payee_firm_uuid=UNKNOWN)), 404, "firm_not_found")
    assert_nothing_changed()


def test_same_key_with_another_body():
    send(one_payment())
    assert_error(send(one_payment(amount="301")), 409, "idempotency_conflict")


def test_not_enough_balance():
    response = send(one_payment(amount="50000.01"))
    assert_error(response, 422, "insufficient_funds")
    assert not any(char.isdigit() for char in response.text)  # the balance is not shown
    assert_nothing_changed()


def test_app_does_not_start_without_a_database(monkeypatch):
    bad_pool = ConnectionPool(make_conninfo(DATABASE_URL, password="wrong"), open=False)
    wait = bad_pool.wait
    monkeypatch.setattr(bad_pool, "wait", lambda: wait(timeout=1))  # the default is 30 seconds
    monkeypatch.setattr("app.main.pool", bad_pool)
    with pytest.raises(PoolTimeout), TestClient(app):
        pass
