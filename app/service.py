import hashlib
import json

from psycopg import Connection

from app.errors import ApiError


def pay(
    conn: Connection, payer_uuid: str, payments: list[tuple[str, int, str]], key: str
) -> tuple[int, bool]:
    """Pay all or nothing. Each payment is (payee_uuid, amount_cents, description).

    Runs in the caller's transaction, so any error rolls everything back.
    Returns the batch id, and True if this request was already paid before.
    """
    request_hash = hashlib.sha256(json.dumps([payer_uuid, payments]).encode()).hexdigest()

    # Lock all firms in id order. Requests that share a firm wait here, and cannot deadlock.
    uuids = {payer_uuid} | {payee_uuid for payee_uuid, _, _ in payments}
    rows = conn.execute(
        "SELECT id, uuid, balance_cents FROM firms"
        " WHERE uuid = ANY(%s) ORDER BY id FOR NO KEY UPDATE",
        (list(uuids),),
    ).fetchall()
    firm_ids = {uuid: firm_id for firm_id, uuid, _ in rows}
    balances = {uuid: balance for _, uuid, balance in rows}

    if payer_uuid not in firm_ids:
        raise ApiError(404, "firm_not_found", f"Firm not found: {payer_uuid}")
    payer_id = firm_ids[payer_uuid]

    # Must be its own statement after the lock, to see a batch that was just committed.
    batch = conn.execute(
        "SELECT id, request_hash FROM payment_batches"
        " WHERE payer_firm_id = %s AND idempotency_key = %s",
        (payer_id, key),
    ).fetchone()
    if batch:
        batch_id, old_hash = batch
        if old_hash != request_hash:
            raise ApiError(
                409, "idempotency_conflict", "This Idempotency-Key was used for another request."
            )
        return batch_id, True

    missing = uuids - firm_ids.keys()
    if missing:
        raise ApiError(404, "firm_not_found", f"Firm not found: {', '.join(sorted(missing))}")

    total = sum(cents for _, cents, _ in payments)
    if balances[payer_uuid] < total:
        raise ApiError(422, "insufficient_funds", "Not enough balance for all payments.")

    with conn.cursor() as cur:
        cur.execute(
            "UPDATE firms SET balance_cents = balance_cents - %s WHERE id = %s", (total, payer_id)
        )
        cur.executemany(
            "UPDATE firms SET balance_cents = balance_cents + %s WHERE id = %s",
            [(cents, firm_ids[payee_uuid]) for payee_uuid, cents, _ in payments],
        )
        batch_id = cur.execute(
            "INSERT INTO payment_batches (payer_firm_id, idempotency_key, request_hash)"
            " VALUES (%s, %s, %s) RETURNING id",
            (payer_id, key, request_hash),
        ).fetchone()[0]
        cur.executemany(
            "INSERT INTO payments"
            " (batch_id, payer_firm_id, payee_firm_id, amount_cents, description)"
            " VALUES (%s, %s, %s, %s, %s)",
            [
                (batch_id, payer_id, firm_ids[payee_uuid], cents, description)
                for payee_uuid, cents, description in payments
            ],
        )
    return batch_id, False
