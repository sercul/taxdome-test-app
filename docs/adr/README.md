# Architecture decision records

One file per decision. Each says what was decided, why, and what it costs.
To change a decision, add a new file and mark the old one "Superseded by NNNN".

| # | Decision |
|---|---|
| [0001](0001-stack.md) | Python, FastAPI, raw SQL with psycopg; no ORM, no migration tool |
| [0002](0002-money.md) | USD only, integer cents, strict amount format |
| [0003](0003-concurrency.md) | One transaction, row locks in id order |
| [0004](0004-idempotency.md) | Required `Idempotency-Key`, stored per payer |
| [0005](0005-auth.md) | JWT bearer token; the token's firm must be the payer |
| [0006](0006-status-codes.md) | One status code per kind of failure; 422 only for "denied" |
| [0007](0007-deployment.md) | Docker Compose, three replicas behind nginx |
| [0008](0008-testing.md) | Tests run against real PostgreSQL, including concurrency |
| [0009](0009-plan-review.md) | Plan reviewed by Codex before building; what was taken and what was not |
| [0010](0010-code-review.md) | Finished code reviewed by Codex; what was fixed and what was not |
