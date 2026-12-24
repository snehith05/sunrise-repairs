"""Booking and cancelling. The rule against double booking is the index in database.py."""

from datetime import date
from uuid import uuid4

from sqlalchemy import Engine, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import slots
from app.database import BOOKED, CANCELLED, Booking
from app.errors import ApiError, invalid_input
from app.schemas import BookingRequest


def free_slots(engine: Engine, day: date) -> list[str]:
    """The slots on this day that can still be booked."""
    problem = slots.problem_with_day(day)
    if problem is not None:
        raise invalid_input(date=problem)

    offered = [slot for slot in slots.slots_on(day) if not slots.has_started(slot)]
    with Session(engine) as session:
        taken = set(session.scalars(select(Booking.slot).where(Booking.status == BOOKED, Booking.slot.in_(offered))))
    return [slot for slot in offered if slot not in taken]


def book(engine: Engine, details: BookingRequest, key: str | None) -> tuple[Booking, bool]:
    """Book the slot. Returns the booking, and whether it is new.

    There is no "is it free?" check before the INSERT, because another request
    could take the slot between the check and the INSERT. The INSERT is the
    check: the database accepts the first one and refuses the rest.
    """
    problem = slots.problem_with_slot(details.slot)
    booking = Booking(
        id=str(uuid4()),
        status=BOOKED,
        idempotency_key=key,
        created_at=timestamp(),
        **details.model_dump(),
    )
    with Session(engine, expire_on_commit=False) as session:
        if problem is None:
            session.add(booking)
            try:
                session.commit()
                return booking, True
            except IntegrityError:
                session.rollback()

        # Not booked. That is fine if this repeats a booking they already have,
        # even when the repeat arrives after the visit has started.
        original = find_original(session, details, key)
        if original is not None:
            return original, False

    if problem is not None:
        raise invalid_input(slot=problem)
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


def cancel(engine: Engine, booking_id: str) -> Booking:
    """Cancel the booking. Its slot is free again straight away.

    Nothing has to be done to the slot itself: a slot is free when no active
    booking holds it. The UPDATE only touches a booking that is still active, so
    cancelling again changes nothing and returns the same answer.
    """
    with Session(engine, expire_on_commit=False) as session:
        session.execute(
            update(Booking)
            .where(Booking.id == booking_id, Booking.status == BOOKED)
            .values(status=CANCELLED, cancelled_at=timestamp())
        )
        session.commit()
        booking = session.get(Booking, booking_id)

    if booking is None:
        raise ApiError(404, "booking_not_found", "There is no booking with this id.")
    return booking


def timestamp() -> str:
    return slots.now().isoformat(timespec="seconds")
