# 0002. USD only, integer cents, strict amount format

Status: accepted, 2026-12-18

## Context

The brief sends amounts as strings in US dollars with at most two decimals, and stores
`balance_cents` and `amount_cents`. Multi-currency was discussed.

## Decision

- **USD only**, as the brief says. No currency field.
- Money is an **integer number of cents** everywhere inside the service and the database.
  It is a decimal string only at the API edge.
- `amount` must be a JSON string. A JSON number is rejected with 400.
- Accepted format: 1 to 10 digits, then optionally a dot and 1 or 2 digits, and more than zero.
  `"300"`, `"5800.5"` and `"1200.75"` are valid. Signs, spaces, exponents, commas, `".5"` and
  `"5."` are not.
- Balance and amount columns are `BIGINT`, not the brief's `INTEGER`.
- A payee may be the payer. It needs the funds like any payment and nets to zero.
  There is no special rule for it.

## Why

- Floats cannot hold cents exactly (`0.1 + 0.2 != 0.3`). A JSON number has already been a
  float by the time we see it, so only strings are accepted.
- A strict format has no surprises: what is not clearly a dollar amount is refused.
- A 32-bit `INTEGER` stops at about $21.4 million, which one large firm could reach.
- The 10-digit limit caps one payment below $10 billion. With at most 1000 payments per
  request, a total cannot overflow `BIGINT`, so no separate limit check is needed.

## Cost

- Multi-currency was dropped. It needs a balance per currency, exchange rates and a new
  request format; the brief asks for none of that.
- The column name `balance_cents` and the two-decimal rule assume USD.
