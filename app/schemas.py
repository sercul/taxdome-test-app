from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.money import parse_amount_to_cents

# A string in the request, an int (cents) after validation.
Amount = Annotated[str, AfterValidator(parse_amount_to_cents)]

# PostgreSQL text cannot store the NUL character.
Description = Annotated[str, Field(max_length=500, pattern=r"^[^\x00]*$")]


class ErrorBody(BaseModel):
    error: str
    message: str


class Payment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Amount
    payee_firm_uuid: UUID
    description: Description


class BulkPaymentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payer_firm_uuid: UUID
    payments: Annotated[list[Payment], Field(min_length=1, max_length=1000)]
