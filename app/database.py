"""The bookings table, and the one rule that stops a slot being sold twice."""

from pathlib import Path

from sqlalchemy import URL, Engine, Index, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

BOOKED = "BOOKED"
CANCELLED = "CANCELLED"


class Base(DeclarativeBase):
    pass


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[str] = mapped_column(primary_key=True)
    slot: Mapped[str]  # when the visit starts, in Pune time, like 2027-02-15T10:00
    service: Mapped[str]
    name: Mapped[str]
    phone: Mapped[str]
    status: Mapped[str]
    idempotency_key: Mapped[str | None] = mapped_column(unique=True)
    created_at: Mapped[str]
    cancelled_at: Mapped[str | None]


# This index is what stops double booking: at most one BOOKED row per slot.
# The database checks it as part of every INSERT, so it holds however many
# requests arrive together, and whichever thread or process handles them.
# Cancelled rows are left out of the index, so cancelling frees the slot.
Index(
    "one_active_booking_per_slot",
    Booking.slot,
    unique=True,
    sqlite_where=Booking.status == BOOKED,
)


def open_database(path: Path) -> Engine:
    engine = create_engine(
        URL.create("sqlite", database=str(path)),
        pool_size=40,  # FastAPI runs up to 40 handlers at once, and each needs a connection
        connect_args={"timeout": 30},  # seconds a write may wait for its turn
    )
    with engine.connect() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")  # if several servers start together, one creates the table
        Base.metadata.create_all(connection)
        connection.commit()
    return engine
