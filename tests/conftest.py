from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from app.config import DATABASE_URL
from app.db import pool

PINECREST = "3f1c9a2e-7b4d-4c1e-9a55-2d8e6f0b7c41"  # id 1, $50,000
LOPEZ = "8b2e4c71-0d3a-4f6e-b1c9-5a7d2e9f4c10"  # id 2, $500
NAIR = "e5f18b3c-2a9d-4c07-8e6b-1d4a7f9c3b25"  # id 3, $2,000
UNKNOWN = "00000000-0000-4000-8000-000000000000"

SEED_BALANCES = {1: 5000000, 2: 50000, 3: 200000}
SAMPLE_BALANCES = {1: 3674875, 2: 170075, 3: 1405050}

DB_FILES = Path(__file__).parent.parent / "db"


@pytest.fixture(scope="session", autouse=True)
def database():
    name = conninfo_to_dict(DATABASE_URL)["dbname"]
    if not name.endswith("_test"):
        pytest.exit("The tests drop the database, so its name must end in _test")

    with psycopg.connect(DATABASE_URL, dbname="postgres", autocommit=True) as conn:
        test_db = sql.Identifier(name)
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(test_db))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(test_db))
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute((DB_FILES / "schema.sql").read_text())

    pool.open(wait=True)
    yield
    pool.close()


@pytest.fixture(autouse=True)
def seed(database):
    with pool.connection() as conn:
        conn.execute("TRUNCATE firms, payment_batches, payments RESTART IDENTITY")
        conn.execute((DB_FILES / "seed.sql").read_text())


def balances() -> dict[int, int]:
    with pool.connection() as conn:
        return dict(conn.execute("SELECT id, balance_cents FROM firms").fetchall())


def row_counts() -> tuple[int, int]:
    """Number of batches and payments."""
    with pool.connection() as conn:
        return conn.execute(
            "SELECT (SELECT count(*) FROM payment_batches), (SELECT count(*) FROM payments)"
        ).fetchone()
