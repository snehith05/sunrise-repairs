"""Small tools the tests share. All names and phone numbers are made up."""

import threading
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.database import BOOKED, Booking

MONDAY_10AM = "2027-02-15T10:00"


def details(**changes):
    """A correct booking request, with any changes a test needs."""
    return {"slot": MONDAY_10AM, "service": "ac", "name": "Asha Test", "phone": "9000000001", **changes}


def active_bookings(engine):
    """The ids of all active bookings, read straight from the database."""
    with Session(engine) as session:
        return list(session.scalars(select(Booking.id).where(Booking.status == BOOKED)))


def book_all_at_once(api, engine, requests):
    """Send every booking request from its own thread and make them collide.

    Starting threads together is not enough: some requests would still arrive
    early and finish before the others begin. So each request is stopped just
    before its INSERT until all of them are there, and then they are released
    together. That is the worst case, every time.

    If the API handled requests one by one, they could never all be there. The
    wait would time out and the test would fail, instead of passing by luck.
    """
    everyone_is_here = threading.Barrier(len(requests), timeout=15)

    def wait_before_insert(connection, cursor, statement, *_):
        if statement.startswith("INSERT"):
            everyone_is_here.wait()

    event.listen(engine, "before_cursor_execute", wait_before_insert)
    try:
        with ThreadPoolExecutor(len(requests)) as threads:
            return list(threads.map(lambda request: api.post("/bookings", **request), requests))
    finally:
        event.remove(engine, "before_cursor_execute", wait_before_insert)
