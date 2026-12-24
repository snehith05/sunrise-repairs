"""The API. Start it with: python run.py"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from app import bookings
from app.database import Booking, open_database
from app.errors import add_error_handlers
from app.schemas import BookingRequest, BookingResponse

DATABASE = Path(__file__).resolve().parent.parent / "sunrise.db"


def create_app(database: Path = DATABASE) -> FastAPI:
    app = FastAPI(title="Sunrise Repairs booking API")
    engine = app.state.engine = open_database(database)
    add_error_handlers(app)

    # The handlers below are plain "def", not "async def". FastAPI then runs each
    # one in its own thread, so a request waiting for the database does not hold
    # up the others.

    @app.post("/bookings", status_code=201, response_model=BookingResponse)
    def book_a_slot(details: BookingRequest) -> Booking:
        return bookings.book(engine, details)

    @app.get("/", include_in_schema=False)
    def home() -> RedirectResponse:
        return RedirectResponse("/docs")

    return app
