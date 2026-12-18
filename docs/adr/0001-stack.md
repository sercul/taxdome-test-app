# 0001. Python, FastAPI, raw SQL with psycopg

Status: accepted, 2026-12-18

## Context

The brief allows Ruby, Python or Go and asks for commonly used libraries. The service has
one endpoint and about five SQL statements. We want it small and easy to read.

## Decision

- Python 3.13 and FastAPI. Endpoints are plain `def`, so FastAPI runs them in its thread pool.
- psycopg 3 with `psycopg_pool`, and SQL written by hand. No ORM.
- The schema is one file, `db/schema.sql`. PostgreSQL loads it on first start. No migration tool.
- Configuration is two environment variables: `DATABASE_URL` and `JWT_SECRET`.
- The brief's two tables keep their names, columns and types, with three changes: `BIGINT`
  for money ([0002](0002-money.md)), constraints, and `payments.batch_id` pointing to the one
  new table ([0004](0004-idempotency.md)).

## Why

- The locking is the important part of this service. In raw SQL the reviewer can see
  `ORDER BY id FOR NO KEY UPDATE` directly, not through an ORM call.
- An ORM and a migration tool would add more code than the service itself has.
- Blocking code with a thread pool is simpler than async and is enough here: each request
  is one short transaction.

## Cost

- The table definitions live only in `schema.sql`. Changing the schema later needs a
  migration tool; add one then.
- A first draft used SQLAlchemy models and Alembic. It was dropped before any commit.
