"""Listing the free slots for a date."""

import pytest

from tests.helpers import MONDAY_10AM, details

MONDAY = "2027-02-15"


def free_slots(api, day):
    answer = api.get("/slots", params={"date": day})
    assert answer.status_code == 200
    return answer.json()["free_slots"]


def test_a_day_without_bookings_lists_every_slot(api):
    assert free_slots(api, MONDAY) == [f"{MONDAY}T{hour}:00" for hour in range(10, 18)]


def test_a_booked_slot_leaves_the_list_and_returns_when_cancelled(api):
    booking = api.post("/bookings", json=details()).json()
    while_booked = free_slots(api, MONDAY)
    api.delete(f"/bookings/{booking['id']}")

    assert MONDAY_10AM not in while_booked and len(while_booked) == 7
    assert MONDAY_10AM in free_slots(api, MONDAY)


def test_every_listed_slot_can_really_be_booked(api):
    answers = [api.post("/bookings", json=details(slot=slot)) for slot in free_slots(api, MONDAY)]

    assert [answer.status_code for answer in answers] == [201] * 8
    assert free_slots(api, MONDAY) == []


def test_sunday_is_closed(api):
    answer = api.get("/slots", params={"date": "2027-02-14"})

    assert answer.json() == {"date": "2027-02-14", "closed": True, "free_slots": []}


def test_today_lists_only_slots_that_have_not_started(api, set_time):
    set_time(f"{MONDAY}T15:00")

    assert free_slots(api, MONDAY) == [f"{MONDAY}T16:00", f"{MONDAY}T17:00"]


def test_the_last_day_open_for_booking(api):
    assert len(free_slots(api, "2027-05-13")) == 8  # 90 days after the test's "today"


@pytest.mark.parametrize(
    "slot, reason",
    [
        ("2027-02-11T10:00", "in the past"),
        ("2027-02-14T10:00", "no slot at this time"),  # Sunday
        ("2027-02-15T09:00", "no slot at this time"),
        ("2027-02-15T10:30", "no slot at this time"),
        ("2027-02-15T18:00", "no slot at this time"),
        ("2027-05-14T10:00", "90 days ahead"),
    ],
)
def test_a_time_the_shop_does_not_offer_cannot_be_booked(api, slot, reason):
    answer = api.post("/bookings", json=details(slot=slot))

    assert answer.status_code == 422
    assert reason in answer.json()["error"]["fields"]["slot"]


def test_a_slot_that_has_started_cannot_be_booked(api, set_time):
    set_time(MONDAY_10AM)
    answer = api.post("/bookings", json=details())

    assert answer.status_code == 422
    assert "already started" in answer.json()["error"]["fields"]["slot"]
