"""The API. Start it with: python run.py"""

from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import RedirectResponse

from app import bookings, slots
from app.database import Booking, open_database
from app.errors import add_error_handlers
from app.schemas import BookingRequest, BookingResponse, Date, ErrorResponse, FreeSlotsResponse, IdempotencyKey

DATABASE = Path(__file__).resolve().parent.parent / "sunrise.db"


def create_app(database: Path = DATABASE) -> FastAPI:
    app = FastAPI(
        title="Sunrise Repairs booking API",
        responses={422: {"model": ErrorResponse, "description": "Something in the request is wrong"}},
    )
    engine = app.state.engine = open_database(database)
    add_error_handlers(app)

    # The handlers below are plain "def", not "async def". FastAPI then runs each
    # one in its own thread, so a request waiting for the database does not hold
    # up the others.

    @app.get("/slots", response_model=FreeSlotsResponse)
    def list_free_slots(date: Date) -> dict:
        return {"date": date, "closed": not slots.slots_on(date), "free_slots": bookings.free_slots(engine, date)}

    @app.post(
        "/bookings",
        status_code=201,
        response_model=BookingResponse,
        responses={
            200: {"model": BookingResponse, "description": "A repeat: the booking they already have"},
            409: {"model": ErrorResponse, "description": "Someone else has this slot"},
        },
    )
    def book_a_slot(details: BookingRequest, response: Response, idempotency_key: IdempotencyKey = None) -> Booking:
        booking, is_new = bookings.book(engine, details, idempotency_key)
        if not is_new:
            response.status_code = 200  # a repeat: the booking they already have, nothing was created
        return booking

    @app.delete(
        "/bookings/{booking_id}",
        response_model=BookingResponse,
        responses={404: {"model": ErrorResponse, "description": "No booking has this id"}},
    )
    def cancel_a_booking(booking_id: str) -> Booking:
        return bookings.cancel(engine, booking_id)

    @app.get("/", include_in_schema=False)
    def home() -> RedirectResponse:
        return RedirectResponse("/docs")

    return app
