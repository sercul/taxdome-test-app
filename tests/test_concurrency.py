import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import psycopg
import pytest
from conftest import LOPEZ, NAIR, PINECREST, SEED_BALANCES, balances, row_counts

from app.config import DATABASE_URL
from app.errors import ApiError
from app.service import pay


def pay_at_once(requests):
    """Run every pay() in its own thread and connection. Return results and ApiErrors."""
    barrier = Barrier(len(requests), timeout=10)

    def run(request):
        with psycopg.connect(DATABASE_URL) as conn:
            barrier.wait()  # all threads start together
            return pay(conn, *request)

    with ThreadPoolExecutor(len(requests)) as threads:
        futures = [threads.submit(run, request) for request in requests]
    errors = [f.exception() for f in futures if f.exception()]
    for error in errors:
        if not isinstance(error, ApiError):
            raise error
    return [f.result() for f in futures if not f.exception()], errors


def test_no_overspending():
    # Each request needs 60% of the balance, so only one can pass.
    results, errors = pay_at_once([(LOPEZ, [(NAIR, 30000, "a")], f"key-{i}") for i in range(10)])
    assert len(results) == 1
    assert [e.status for e in errors] == [422] * 9
    assert balances() == {1: 5000000, 2: 20000, 3: 230000}
    assert row_counts() == (1, 1)


def test_same_request_at_once_pays_once():
    results, errors = pay_at_once([(PINECREST, [(NAIR, 100, "a")], "same-key")] * 8)
    assert errors == []
    assert len({batch_id for batch_id, _ in results}) == 1
    assert [replayed for _, replayed in results].count(False) == 1
    assert balances() == {1: 4999900, 2: 50000, 3: 200100}
    assert row_counts() == (1, 1)


def test_firms_paying_each_other_do_not_deadlock():
    rounds = 10
    requests = []
    for i in range(rounds):
        requests += [
            (PINECREST, [(LOPEZ, 100, "a"), (NAIR, 200, "b")], f"key-{i}"),
            (LOPEZ, [(NAIR, 300, "a"), (PINECREST, 50, "b")], f"key-{i}"),
            (NAIR, [(PINECREST, 500, "a"), (LOPEZ, 600, "b")], f"key-{i}"),
        ]

    results, errors = pay_at_once(requests)

    assert errors == []
    assert len(results) == len(requests)
    assert balances() == {
        1: SEED_BALANCES[1] + rounds * (50 + 500 - 300),
        2: SEED_BALANCES[2] + rounds * (100 + 600 - 350),
        3: SEED_BALANCES[3] + rounds * (200 + 300 - 1100),
    }


def wait_until_blocked(conn):
    for _ in range(500):
        if conn.execute(
            "SELECT 1 FROM pg_stat_activity"
            " WHERE datname = current_database() AND wait_event_type = 'Lock'"
        ).fetchone():
            return
        time.sleep(0.01)
    pytest.fail("the payment did not wait for the lock")


def test_payment_waits_for_lock_and_sees_new_balance():
    def run():
        with psycopg.connect(DATABASE_URL) as conn:
            return pay(conn, LOPEZ, [(NAIR, 30000, "a")], "key-1")

    with (
        ThreadPoolExecutor(1) as threads,
        psycopg.connect(DATABASE_URL) as holder,
        psycopg.connect(DATABASE_URL, autocommit=True) as watcher,
    ):
        holder.execute("UPDATE firms SET balance_cents = 100 WHERE uuid = %s", (LOPEZ,))
        payment = threads.submit(run)
        wait_until_blocked(watcher)
        holder.commit()

        with pytest.raises(ApiError) as error:
            payment.result(timeout=10)
    assert error.value.status == 422
    assert balances() == {1: 5000000, 2: 100, 3: 200000}
