"""What callers send, and what they get back."""

from typing import Annotated

from fastapi import Header
from pydantic import BaseModel, ConfigDict

IdempotencyKey = Annotated[
    str | None,
    Header(
        min_length=1,
        max_length=200,
        description="A random id the phone makes once per booking and sends again with every retry.",
    ),
]


class BookingRequest(BaseModel):
    slot: str
    service: str
    name: str
    phone: str


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slot: str
    service: str
    name: str
    phone: str
    status: str
    created_at: str
    cancelled_at: str | None
