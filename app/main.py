from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import service
from app.auth import current_firm
from app.db import pool
from app.errors import ApiError
from app.money import format_cents
from app.schemas import BulkPaymentRequest, ErrorBody


@asynccontextmanager
async def lifespan(app: FastAPI):
    with pool:
        pool.wait()  # do not start without a working database
        yield


app = FastAPI(title="Firm bulk payments", lifespan=lifespan)


@app.exception_handler(ApiError)
def handle_api_error(request: Request, error: ApiError):
    headers = {"WWW-Authenticate": "Bearer"} if error.status == 401 else None
    return JSONResponse({"error": error.code, "message": error.message}, error.status, headers)


# FastAPI answers 422 by default. Here 422 only means "not enough balance".
@app.exception_handler(RequestValidationError)
def handle_invalid_request(request: Request, error: RequestValidationError):
    first = error.errors()[0]
    field = ".".join(str(part) for part in first["loc"])
    return JSONResponse({"error": "invalid_request", "message": f"{field}: {first['msg']}"}, 400)


# FastAPI raises a plain 400 when it cannot read the body at all, like broken UTF-8.
@app.exception_handler(400)
def handle_unreadable_body(request: Request, error: HTTPException):
    return JSONResponse({"error": "invalid_request", "message": error.detail}, 400)


@app.post(
    "/bulk-payments",
    status_code=201,
    responses={code: {"model": ErrorBody} for code in (400, 401, 403, 404, 409, 422)},
)
def create_bulk_payment(
    body: BulkPaymentRequest,
    response: Response,
    firm_uuid: Annotated[str, Depends(current_firm)],
    idempotency_key: Annotated[str, Header(min_length=1, max_length=255)],
):
    payer_uuid = str(body.payer_firm_uuid)
    if firm_uuid != payer_uuid:
        raise ApiError(403, "forbidden", "The token belongs to another firm.")

    payments = [(str(p.payee_firm_uuid), p.amount, p.description) for p in body.payments]
    with pool.connection() as conn:
        batch_id, replayed = service.pay(conn, payer_uuid, payments, idempotency_key)

    if replayed:
        response.headers["Idempotent-Replayed"] = "true"
    return {
        "batch_id": batch_id,
        "payment_count": len(payments),
        "total_amount": format_cents(sum(cents for _, cents, _ in payments)),
    }
