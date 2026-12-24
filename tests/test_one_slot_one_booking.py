"""One slot can be booked once, even if 20 requests for it arrive at the same moment."""

from collections import Counter

from sqlalchemy import text

from tests.helpers import active_bookings, book_all_at_once, details


def twenty_customers():
    """20 different people. Copies of one request would only test repeats."""
    return [{"json": details(name=f"Customer {n}", phone=f"90000000{n:02}")} for n in range(1, 21)]


def test_20_requests_for_one_slot_and_exactly_one_wins(api, engine):
    answers = book_all_at_once(api, engine, twenty_customers())

    assert Counter(answer.status_code for answer in answers) == {201: 1, 409: 19}

    winners = [answer.json() for answer in answers if answer.status_code == 201]
    losers = [answer.json() for answer in answers if answer.status_code == 409]
    assert active_bookings(engine) == [winners[0]["id"]]
    assert all(loser["error"]["code"] == "slot_taken" for loser in losers)


def test_without_the_database_index_all_20_would_win(api, engine):
    """Shows why the test above passes: it is the index, not luck or timing.

    Same requests, same code. Only the index is gone, and the slot is sold 20 times.
    """
    with engine.begin() as connection:
        connection.execute(text("DROP INDEX one_active_booking_per_slot"))

    answers = book_all_at_once(api, engine, twenty_customers())

    assert Counter(answer.status_code for answer in answers) == {201: 20}
    assert len(active_bookings(engine)) == 20
