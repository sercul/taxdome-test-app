# 0004. Required Idempotency-Key, stored per payer

Status: accepted, 2026-12-18

## Context

Locks stop two different requests from overspending. They do not stop the **same** request
from being paid twice. A client sends a request, the network drops the answer, the client
sends it again: without protection the firm pays twice. The brief does not mention this.

## Decision

- Every request must carry an `Idempotency-Key` header (1 to 255 characters).
- A successful request stores one row in `payment_batches` with the payer, the key and a
  SHA-256 hash of the request. `(payer_firm_id, idempotency_key)` is unique.
- Same payer, same key, same hash: return the first result again (201, header
  `Idempotent-Replayed: true`). Nothing is paid.
- Same payer, same key, different hash: 409.
- A denied request (422) stores nothing. Sending it again with the same key is checked afresh.
- Keys never expire.

## Why

- The lookup happens **after** the payer row is locked and as its own statement. Two
  requests with the same key cannot both be past the lock, and at `READ COMMITTED` each
  statement sees what was committed before it started. So the second one always finds the
  first one's batch. The unique constraint backs this up.
- The hash is built from parsed values (UUIDs, cents, descriptions, in order). `"300"` and
  `"300.00"` are the same request. A different order is a different request.
- The response holds only the batch id, the count and the total, so a replay returns
  exactly the same body.
- A denial changes nothing, so there is nothing to protect by remembering it.

## Cost

- The header is not in the brief. The brief's JSON sent with no headers gets 401
  (see [0005](0005-auth.md)); with a token but no key it gets 400. `make sample` adds the headers.
- The table grows without limit. Expiry is left for later.
