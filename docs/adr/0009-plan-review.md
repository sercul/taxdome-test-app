# 0009. Plan reviewed by Codex before building

Status: accepted, 2026-12-18

## Context

The plan was written with Claude Code. Before any code, it was sent to a second model for
an independent review: Codex CLI 0.171.0, model `gpt-6.2-sol`, read-only.
The raw files are in [`../ai-logs/codex-plan-review/`](../ai-logs/codex-plan-review/).
The plan sent there is an earlier, larger version; [`../PLAN.md`](../PLAN.md) is the current one.

## What the review said

- The money path is sound: no overdraft, double debit, lost credit or half-applied batch.
- The lock order holds in PostgreSQL, as long as firm ids never change.
- The idempotency lookup is safe because it is a separate statement after the lock.

## Taken from the review

- Test a failure after the debit and credits, not only denials.
- No default JWT secret in Compose.
- Write down what the lock order depends on ([0003](0003-concurrency.md)).
- Use `FOR NO KEY UPDATE`.
- Build the response only from fixed data, so a replay is identical.
- No balance in the 422 body. Limit the length of the amount string.
- Load the seed only once.
- Assert each firm's balance in concurrency tests, and add a test that really waits on a lock.
- Test "denied, then funded, then the same key".

## Not taken

| Advice | Why not |
|---|---|
| Drop JWT so the brief's JSON works with no headers | Checking who the payer is matters more to us. `make sample` sends the headers. |
| Make `Idempotency-Key` optional | The token is already a required header, so one more costs nothing. |
| Cut the three replicas and nginx | They show the brief's "multiple load-balanced instances" and cost one config file. |
| Handle credit overflow at the `BIGINT` limit | It rolls back safely and needs about $92 quadrillion. |
| Hide whether a payee exists | Firm UUIDs are random and not secret between firms. |

## Changed after the review, for simplicity

The reviewed plan had retries, timeouts, an ORM and a migration tool. The author asked
for the smallest service that is still safe and tested, so those were removed
([0001](0001-stack.md), [0003](0003-concurrency.md)). The review's points about retry
handling no longer apply.
