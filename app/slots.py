"""The shop's clock."""

from datetime import datetime, timedelta, timezone

PUNE = timezone(timedelta(hours=5, minutes=30))  # India has one time zone and no summer time


def now() -> datetime:
    """The time in Pune, wherever the server runs."""
    return datetime.now(PUNE)
