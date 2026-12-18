# 0003. One transaction, row locks in id order

Status: accepted, 2026-12-18

## Context

The server runs as several instances behind a load balancer. Two requests for the same
payer can arrive at two instances at the same moment. Both could read the same balance,
both could decide there is enough, and the firm would spend the same money twice.
A lock inside one process cannot stop this. Only the database can.

## Decision

The whole request is one database transaction at `READ COMMITTED`:

1. Lock the payer and all payees in one statement, in ascending `id` order:
   `SELECT ... FROM firms WHERE uuid = ANY(...) ORDER BY id FOR NO KEY UPDATE`.
2. Check the balance on the locked row.
3. Debit, credit, insert the batch and the payments.
4. Commit. Any error rolls everything back.

`firms.balance_cents` also has `CHECK (balance_cents >= 0)`.

## Why

- With the payer row locked, a second request for the same payer waits. When it gets the
  lock it reads the balance the first request committed.
- Locking in `id` order prevents deadlocks. If A pays B while B pays A, both take the
  lower id first, so one simply waits for the other.
- `FOR NO KEY UPDATE` is the lock a balance update takes anyway. Unlike `FOR UPDATE`, it
  does not block inserts that only reference the firm.
- The `CHECK` is the last line of defence: the database refuses an overdraft even if the
  code has a bug.
- One transaction gives all-or-nothing for free, which is the brief's main rule.

## Rules this depends on

- A firm's `id` never changes.
- Any other code that locks several firms must also lock them in ascending `id` order.

## Cost

- A firm that many others pay at the same time becomes a queue: those requests run one by one.
- There are no lock timeouts and no retry on deadlock. If the database fails a request,
  the client gets a 500, nothing is written, and it can retry safely with the same
  `Idempotency-Key`.
- A balance near the `BIGINT` limit (about $92 quadrillion) would make a credit fail and
  roll back. Not handled.
