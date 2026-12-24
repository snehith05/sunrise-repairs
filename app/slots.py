"""Which slots the shop offers. Nothing in this file knows about bookings.

A slot is named by its start time in Pune, for example 2027-02-15T10:00.
"""

from datetime import date, datetime, timedelta, timezone

PUNE = timezone(timedelta(hours=5, minutes=30))  # India has one time zone and no summer time

FIRST_VISIT = 10  # visits start every hour from 10:00 to 17:00
LAST_VISIT = 17
SUNDAY = 6
DAYS_AHEAD = 90


def now() -> datetime:
    """The time in Pune, wherever the server runs."""
    return datetime.now(PUNE)


def slots_on(day: date) -> list[str]:
    """Every slot the shop offers on this day, booked or not."""
    if day.weekday() == SUNDAY:
        return []
    return [f"{day}T{hour:02}:00" for hour in range(FIRST_VISIT, LAST_VISIT + 1)]


def has_started(slot: str) -> bool:
    return datetime.fromisoformat(slot).replace(tzinfo=PUNE) <= now()


def problem_with_day(day: date) -> str | None:
    """Why nobody can book on this day, or None if they can."""
    today = now().date()
    last_day = today + timedelta(days=DAYS_AHEAD)
    if day < today:
        return "This date is in the past."
    if day > last_day:
        return f"Bookings are open {DAYS_AHEAD} days ahead. The last date is {last_day}."
    return None


def problem_with_slot(slot: str) -> str | None:
    """Why this slot cannot be booked, or None if it can."""
    day = datetime.fromisoformat(slot).date()
    problem = problem_with_day(day)
    if problem is None and slot not in slots_on(day):
        hours = f"every hour from {FIRST_VISIT}:00 to {LAST_VISIT}:00, Monday to Saturday"
        problem = f"There is no slot at this time. Slots start {hours}."
    if problem is None and has_started(slot):
        problem = "This slot has already started."
    return problem
