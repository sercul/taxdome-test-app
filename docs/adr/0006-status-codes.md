# 0006. One status code per kind of failure

Status: accepted, 2026-12-18

## Context

The brief names two codes: 201 for created and 422 for denied (not enough balance).
It says nothing about bad input, unknown firms or auth. FastAPI uses 422 for validation
errors by default, which would mix "your JSON is wrong" with "you cannot afford this".

## Decision

| Code | Meaning |
|---|---|
| 201 | Created, or a replay of a created batch |
| 400 | Bad JSON, bad field, missing `Idempotency-Key` |
| 401 | Missing, bad or expired token |
| 403 | Token is for a different firm than the payer |
| 404 | Payer or payee does not exist |
| 409 | `Idempotency-Key` reused with a different body |
| 422 | Not enough balance |

- FastAPI's validation handler is overridden to return 400.
- Every error in the table has the body `{"error": "<code>", "message": "<text>"}`. Others,
  like nginx's 413 for a body over 8 MB, do not.
- Error bodies never include a balance.
- In code there is one exception, `ApiError(status, code, message)`, and one handler for it.

## Why

- 422 then means exactly what the brief says it means. A client can tell "fix your
  request" (400) from "add funds" (422) from "you already sent this" (409).
- One exception class is enough for a service this small.

## Cost

- The service layer knows HTTP status codes. Acceptable at this size.
- A reviewer who expects 422 for a malformed body gets 400. The README says so.
