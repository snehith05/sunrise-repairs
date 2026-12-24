"""What callers send, and what they get back."""

from datetime import date, datetime
from typing import Annotated

from fastapi import Header, Query
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict


def read_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Send a real date written as YYYY-MM-DD, for example 2027-02-15.") from None


def read_slot(value: str) -> str:
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M").isoformat(timespec="minutes")
    except ValueError:
        raise ValueError("Send a slot from GET /slots, written like 2027-02-15T10:00.") from None


Date = Annotated[date, BeforeValidator(read_date), Query(description="Written as YYYY-MM-DD.")]
Slot = Annotated[str, AfterValidator(read_slot)]

IdempotencyKey = Annotated[
    str | None,
    Header(
        min_length=1,
        max_length=200,
        description="A random id the phone makes once per booking and sends again with every retry.",
    ),
]


class FreeSlotsResponse(BaseModel):
    date: date
    closed: bool
    free_slots: list[str]


class BookingRequest(BaseModel):
    slot: Slot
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
