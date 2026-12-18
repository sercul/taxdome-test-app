import psycopg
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

from app.db import pool
from app.errors import ApiError
from app.service import pay


def run_pay(payer, payments, key="key-1"):
    with pool.connection() as conn:
        return pay(conn, payer, payments, key)


def test_sample():
    batch_id, replayed = run_pay(
        PINECREST,
        [(NAIR, 625000, "Overflow"), (NAIR, 580050, "Amended"), (LOPEZ, 120075, "Cleanup")],
    )

    assert not replayed
    assert balances() == SAMPLE_BALANCES
    assert row_counts() == (1, 3)
    with pool.connection() as conn:
        rows = conn.execute(
            "SELECT batch_id, payer_firm_id, payee_firm_id, amount_cents, description"
            " FROM payments ORDER BY id"
        ).fetchall()
    assert rows == [
        (batch_id, 1, 3, 625000, "Overflow"),
        (batch_id, 1, 3, 580050, "Amended"),
        (batch_id, 1, 2, 120075, "Cleanup"),
    ]


def test_exact_balance_is_enough():
    run_pay(LOPEZ, [(NAIR, 30000, "a"), (PINECREST, 20000, "b")])
    assert balances() == {1: 5020000, 2: 0, 3: 230000}


def test_one_cent_too_much_denies_everything():
    with pytest.raises(ApiError) as error:
        run_pay(LOPEZ, [(NAIR, 30000, "a"), (PINECREST, 20001, "b")])
    assert error.value.status == 422
    assert balances() == SEED_BALANCES
    assert row_counts() == (0, 0)


def test_paying_yourself_changes_nothing():
    run_pay(LOPEZ, [(LOPEZ, 50000, "a")])
    assert balances() == SEED_BALANCES
    assert row_counts() == (1, 1)


def test_paying_yourself_needs_the_funds():
    with pytest.raises(ApiError) as error:
        run_pay(LOPEZ, [(LOPEZ, 50001, "a")])
    assert error.value.status == 422
    assert row_counts() == (0, 0)


@pytest.mark.parametrize(("payer", "payee"), [(PINECREST, UNKNOWN), (UNKNOWN, NAIR)])
def test_unknown_firm(payer, payee):
    with pytest.raises(ApiError) as error:
        run_pay(payer, [(LOPEZ, 100, "a"), (payee, 100, "b")])
    assert error.value.status == 404
    assert balances() == SEED_BALANCES
    assert row_counts() == (0, 0)


def test_replay_pays_once():
    batch_id, _ = run_pay(PINECREST, [(NAIR, 100, "a")])
    assert run_pay(PINECREST, [(NAIR, 100, "a")]) == (batch_id, True)
    assert balances() == {1: 4999900, 2: 50000, 3: 200100}
    assert row_counts() == (1, 1)


@pytest.mark.parametrize("payment", [(NAIR, 200, "a"), (UNKNOWN, 100, "a")])
def test_same_key_with_another_body(payment):
    run_pay(PINECREST, [(NAIR, 100, "a")])
    with pytest.raises(ApiError) as error:
        run_pay(PINECREST, [payment])
    assert error.value.status == 409
    assert row_counts() == (1, 1)


def test_two_firms_can_use_the_same_key():
    run_pay(PINECREST, [(NAIR, 100, "a")])
    _, replayed = run_pay(LOPEZ, [(NAIR, 100, "a")])
    assert not replayed


def test_denied_request_can_be_sent_again_after_funding():
    with pytest.raises(ApiError):
        run_pay(LOPEZ, [(NAIR, 60000, "a")])
    run_pay(PINECREST, [(LOPEZ, 10000, "funds")])

    _, replayed = run_pay(LOPEZ, [(NAIR, 60000, "a")])

    assert not replayed
    assert balances() == {1: 4990000, 2: 0, 3: 260000}


def test_failure_after_money_moved_rolls_everything_back():
    # psycopg refuses the NUL byte in the last INSERT, after the debit and the credits.
    with pytest.raises(psycopg.DataError):
        run_pay(PINECREST, [(NAIR, 100, "ok"), (LOPEZ, 100, "bad \x00")])
    assert balances() == SEED_BALANCES
    assert row_counts() == (0, 0)


def test_database_refuses_negative_balance():
    with pytest.raises(psycopg.errors.CheckViolation), pool.connection() as conn:
        conn.execute("UPDATE firms SET balance_cents = -1 WHERE id = 1")
