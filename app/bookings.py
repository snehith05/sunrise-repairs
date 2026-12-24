"""Booking a slot. The rule against double booking is the index in database.py."""

from uuid import uuid4

from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import slots
from app.database import BOOKED, Booking
from app.errors import ApiError
from app.schemas import BookingRequest


def book(engine: Engine, details: BookingRequest, key: str | None) -> tuple[Booking, bool]:
    """Book the slot. Returns the booking, and whether it is new.

    There is no "is it free?" check before the INSERT, because another request
    could take the slot between the check and the INSERT. The INSERT is the
    check: the database accepts the first one and refuses the rest.
    """
    booking = Booking(
        id=str(uuid4()),
        status=BOOKED,
        idempotency_key=key,
        created_at=slots.now().isoformat(timespec="seconds"),
        **details.model_dump(),
    )
    with Session(engine, expire_on_commit=False) as session:
        session.add(booking)
        try:
            session.commit()
            return booking, True
        except IntegrityError:
            session.rollback()

        # Refused. That is fine if this is a repeat of a booking they already have.
        original = find_original(session, details, key)
        if original is not None:
            return original, False

    raise ApiError(409, "slot_taken", "Someone else has this slot. Please pick another one.")


def find_original(session: Session, details: BookingRequest, key: str | None) -> Booking | None:
    """The booking that this request repeats, if there is one.

    A repeat breaks two rules at once: the key is already used and the slot is
    already taken. The database reports only one of them, so instead of reading
    the error we look for the key first, and then at who has the slot.
    """
    if key is not None:
        original = session.scalar(select(Booking).where(Booking.idempotency_key == key))
        if original is not None:
            if not same_details(original, details):
                raise ApiError(
                    422,
                    "idempotency_key_reused",
                    "This Idempotency-Key was already used for a different booking. Use a new key for a new booking.",
                )
            return original

    # Without a key, the same details for the same slot are treated as a repeat.
    holder = session.scalar(select(Booking).where(Booking.slot == details.slot, Booking.status == BOOKED))
    if holder is not None and same_details(holder, details):
        return holder
    return None


def same_details(booking: Booking, details: BookingRequest) -> bool:
    return all(getattr(booking, field) == value for field, value in details.model_dump().items())
