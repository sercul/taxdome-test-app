# Firm bulk payments

A web service that lets one firm pay many firms in one request. Either every payment in the
request is made (201), or none is (422, not enough balance).

Python 3.13, FastAPI, psycopg 3 (plain SQL), PostgreSQL 17, Docker Compose.

## Run it

You need Docker with Compose. The shortcuts also use `make`, `curl` and `openssl`.

```sh
make up         # database, 3 app replicas, nginx on http://localhost:8080
make sample     # send the brief's sample request with a token and a new Idempotency-Key
make balances   # balance of each firm, in cents

make sample-no-funds    # 422: the total is above the balance, so nothing is paid
make sample-wrong-firm  # 403: Lopez's token, but Pinecrest is the payer

make test       # all tests, against a separate database
make lint
make down       # stop and delete the database; the next "make up" starts from the seed
```

After one `make sample` on a fresh database:

| Firm | Before | After |
|---|---|---|
| Pinecrest CPA Group | 5000000 | 3674875 |
| Lopez Bookkeeping | 50000 | 170075 |
| Nair Tax Services | 200000 | 1405050 |

### Without make

```sh
(umask 077; printf "JWT_SECRET=%s\nDB_PASSWORD=%s\n" $(openssl rand -hex 32) $(openssl rand -hex 32) > .env)
docker compose up -d --build --wait

TOKEN=$(docker compose exec -T app python -m app.auth 3f1c9a2e-7b4d-4c1e-9a55-2d8e6f0b7c41)

curl -i http://localhost:8080/bulk-payments \
  -H "Authorization: Bearer $TOKEN" \
  -H "Idempotency-Key: my-first-request" \
  -H "Content-Type: application/json" \
  -d @examples/sample_request.json

docker compose exec -T db psql -U payments -c "SELECT id, name, balance_cents FROM firms ORDER BY id"

docker compose run --rm --build tests
```

Send the same `curl` again: the answer is the same, with the header
`Idempotent-Replayed: true`, and no money moves.

## The solution

One endpoint, `POST /bulk-payments`. The money path is one function, `pay()` in
[`app/service.py`](app/service.py), and it is one database transaction:

1. Lock the payer and all payees, always in `id` order.
2. If this `Idempotency-Key` was already paid, return the first result.
3. Check the balance. Not enough: 422 and nothing is written.
4. Debit the payer, credit the payees, insert the payments, commit.

- **Several instances.** The lock is in the database, so it works across replicas. A second
  request for the same payer waits, then sees the new balance. The fixed lock order prevents
  deadlocks. `CHECK (balance_cents >= 0)` is the last line of defence.
- **Retries.** If the client loses our answer and sends the request again, it must not pay
  twice. That is what the `Idempotency-Key` is for.
- **Who is paying.** The token says which firm is calling, and it must be the payer.
- **Money** is an integer number of cents. Floats are never used.

| Code | When |
|---|---|
| 201 | Paid, or a replay of a paid request |
| 400 | Bad JSON, bad field, missing `Idempotency-Key` |
| 401 / 403 | Bad token / the token belongs to another firm |
| 404 | Payer or payee does not exist |
| 409 | `Idempotency-Key` already used for a different request |
| 422 | Not enough balance |

The reasons and costs of each decision are in [`docs/adr/`](docs/adr/README.md).

## Where it differs from the brief

- **Two required headers:** `Authorization` and `Idempotency-Key`. The brief's JSON sent
  without them gets 401. `make sample` adds both.
- **400 and 404, not 422,** for bad input and unknown firms. 422 only means "denied".
- **One extra table and column:** `payment_batches` and `payments.batch_id`, for the
  idempotency keys.
- **`BIGINT`, not `INTEGER`:** a 32-bit balance stops at about $21 million.

## How it is tested

`make test` runs against real PostgreSQL, because the risks are in locks and transactions.
The most important tests:

- The sample request gives exactly the brief's balances.
- Ten requests at once, each for 60% of the balance: exactly one is paid.
- The same request eight times at once: paid once.
- Three firms paying each other at once: no deadlock, exact balances.
- A failure after the money has moved: everything is rolled back.

To check the concurrency tests themselves, I removed the row lock, and then made the lock
order random. They failed both times, with overdrafts refused by the `CHECK` and deadlocks.

## Issues on the way

- **nginx sent every request to one replica.** Each nginx worker counts its own turns, and
  all of them start at the first replica. A shared `zone` fixed it. No test showed this,
  only counting requests in the logs of the running replicas.
- **nginx reads replica addresses only at start.** After a rebuild it would use old ones, so
  Compose restarts it together with the app.
- **FastAPI uses 422 for validation errors,** which would mix with "denied". Its handler is
  overridden to return 400.

- **A second model reviewed the finished code.** It found no way to lose or double money, but
  it did find a wrong status code, an app that started without a database, and some loose local
  defaults. See [ADR 0010](docs/adr/0010-code-review.md).

## Assumptions

- US dollars only.
- Another service signs in the user and issues the token. Here a small command does that.
- A firm may pay itself. It needs the funds, and the balance does not change.
- At most 1000 payments per request, 500 characters per description.
- The service never creates firms. The brief's seed sets the ids itself, so a new firm added
  by hand needs an `id` too.
- A firm's `id` never changes, and any other code that locks several firms uses `id` order.

## Possible improvements

- RS256 tokens checked with the identity provider's public key, plus `iss` and `aud`.
- A double-entry ledger table, and a job that compares balances with it.
- Lock and statement timeouts, and a retry on deadlock.
- Expiry of old idempotency keys.
- A migration tool, once the schema starts to change.
- Rate limits, request ids in logs, metrics.
- Several currencies.

## How AI was used

| Tool | Where |
|---|---|
| Claude Code (Fable 5.2) | Understanding the brief, the plan, the decision records |
| Codex CLI (`gpt-6.2-sol`) | Independent review of the plan ([what was taken and what was not](docs/adr/0009-plan-review.md)) |
| Claude Code (Opus 5.5) | Writing the code, tests and this README from the plan |
| Codex CLI (`gpt-6.2-sol`) | Independent review of the finished code ([what was taken and what was not](docs/adr/0010-code-review.md)) |

The plan is in [`docs/PLAN.md`](docs/PLAN.md), the raw logs in [`docs/ai-logs/`](docs/ai-logs/).

## Two quick questions

- **How much time did you spend on this task?** TODO(author): less than 3h / 3h to 6h / more than 6h
- **How proud are you of your work?** TODO(author): very proud / fairly proud / good enough / somewhat disappointed
