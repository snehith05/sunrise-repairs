"""Booking a slot. The rule against double booking is the index in database.py."""

from uuid import uuid4

from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import slots
from app.database import BOOKED, Booking
from app.errors import ApiError
from app.schemas import BookingRequest


def book(engine: Engine, details: BookingRequest) -> Booking:
    """Book the slot, or raise an error if someone else has it.

    There is no "is it free?" check before the INSERT, because another request
    could take the slot between the check and the INSERT. The INSERT is the
    check: the database accepts the first one and refuses the rest.
    """
    booking = Booking(
        id=str(uuid4()),
        status=BOOKED,
        created_at=slots.now().isoformat(timespec="seconds"),
        **details.model_dump(),
    )
    with Session(engine, expire_on_commit=False) as session:
        session.add(booking)
        try:
            session.commit()
        except IntegrityError:
            raise ApiError(409, "slot_taken", "Someone else has this slot. Please pick another one.") from None
    return booking
