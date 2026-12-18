# 0008. Tests run against real PostgreSQL, including concurrency

Status: accepted, 2026-12-18

## Context

The brief leaves the level of testing to us. The risks here are in the database: locks,
transactions and constraints. A mock or SQLite would not show any of them.

## Decision

- All tests run in Docker against PostgreSQL, in a separate `payments_test` database that
  is dropped and created at the start of each run.
- Each test starts from the brief's three firms.
- Four groups: amount parsing, the money path, concurrency, and the HTTP API.
- The concurrency tests use threads with one database connection each. For the database
  this is the same as several app instances.

The full list is in [`../PLAN.md`](../PLAN.md#tests). The ones that matter most:

- The brief's sample gives exactly the brief's balances.
- A failure **after** the debit and credits leaves everything unchanged.
- Ten requests at once that each need 60% of the balance: exactly one succeeds.
- The same key sent eight times at once: one batch, one debit.
- Firms paying each other in a ring at once: no deadlock, exact balances.
- A request that must wait for a held lock, and then sees the committed balance.

## Why

- A denial test that stops before any write proves nothing about rollback. Only a
  failure after the money has moved does.
- Checking each firm's exact balance catches a credit sent to the wrong firm. Checking
  only the total would not.
- The held-lock test proves real waiting, without depending on thread timing.

## Cost

- Tests need Docker and take a few seconds longer than mocked tests.
- The `conftest.py` refuses to run unless the database name ends in `_test`, because it
  drops the database.
