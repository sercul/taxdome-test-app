# 0010. Finished code reviewed by Codex

Status: accepted, 2026-12-18

## Context

The code was written with Claude Code. Codex CLI then reviewed it, read-only. The prompt,
the answer and the raw session are in
[`../ai-logs/codex-code-review/`](../ai-logs/codex-code-review/).

It found no way to overspend, pay twice, lose a credit or store half a batch.

## Fixed

- A reused `Idempotency-Key` with a changed request and an unknown payee gave 404. It now
  gives 409, as [0004](0004-idempotency.md) says: the key is checked before the payees.
- The app started, and looked healthy, when it could not log in to the database. It now
  waits for a connection at start and stops if there is none.
- The database password was in the repo. It is now random and in `.env`, like `JWT_SECRET`.
- Port 8080 was open to the network over plain HTTP. It is now open to this machine only.
- The manual steps in the README made an `.env` that other local users could read.
- A token with an upper-case firm UUID gave 403. It now works. A `sub` that is not a UUID gives 401.
- `/docs` described 422 as a validation error. It now lists the real error codes.
- `make sample` fails when the service answers with an error.
- Payments to yourself are tested for stored rows and for missing funds.
- One sentence each in [0004](0004-idempotency.md) and [0006](0006-status-codes.md) was not exact.

## Not changed

| Finding | Why not |
|---|---|
| Broken JSON gets 400 even without a token | FastAPI reads the body before it checks the token. Changing that needs awkward code, and nginx limits a body to 8 MB. The test that claimed more was renamed. |
| The seed sets ids, so the next generated id collides | The seed is the brief's, word for word. The service never creates firms. |
| The held-lock test could see another blocked session | Nothing else uses the test database. |
| The rollback test would still pass if `pay()` refused a NUL before writing | `pay()` does not check descriptions. |

## Cost

- `.env` now needs two values. A database volume keeps the password it was created with, so
  a new `.env` needs a fresh volume (`make down`).
