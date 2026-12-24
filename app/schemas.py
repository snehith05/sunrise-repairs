"""What callers send, and what they get back.

Each read_... function tidies one value or says what is wrong with it. Tidying
matters for repeats too: "+91 90000 00001" and "9000000001" are the same person.
"""

import re
import unicodedata
from datetime import date, datetime
from typing import Annotated, Literal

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


def read_service(value: object) -> object:
    """Accept "AC" and "Washing machine" as well as ac and washing_machine."""
    return "_".join(value.lower().split()) if isinstance(value, str) else value


def read_name(value: str) -> str:
    name = " ".join(value.split())
    if not any(character.isalpha() for character in name):
        raise ValueError("Send the customer's name.")
    if len(name) > 80:
        raise ValueError("Send a name of at most 80 characters.")
    if any(unicodedata.category(character) in ("Cc", "Cs") for character in name):
        raise ValueError("Send a name without control characters or broken emoji.")
    return name


def read_phone(value: str) -> str:
    number = re.fullmatch(r"(?:\+?91|0)?([6-9][0-9]{9})", re.sub(r"[\s().-]", "", value))
    if number is None:
        raise ValueError("Send an Indian mobile number: 10 digits, starting with 6, 7, 8 or 9.")
    return "+91" + number[1]


Date = Annotated[date, BeforeValidator(read_date), Query(description="Written as YYYY-MM-DD.")]
Slot = Annotated[str, AfterValidator(read_slot)]
Service = Annotated[Literal["ac", "fridge", "washing_machine", "geyser"], BeforeValidator(read_service)]
Name = Annotated[str, AfterValidator(read_name)]
Phone = Annotated[str, AfterValidator(read_phone)]
IdempotencyKey = Annotated[
    str | None,
    Header(
        alias="Idempotency-Key",
        min_length=1,
        max_length=200,
        description="A random id the phone makes once per booking and sends again with every retry.",
    ),
]


class BookingRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"slot": "2027-02-15T10:00", "service": "ac", "name": "Asha Test", "phone": "9000000001"}]
        }
    )

    slot: Slot
    service: Service
    name: Name
    phone: Phone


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


class FreeSlotsResponse(BaseModel):
    date: date
    closed: bool
    free_slots: list[str]


class ErrorDetail(BaseModel):
    code: str
    message: str
    fields: dict[str, str] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
