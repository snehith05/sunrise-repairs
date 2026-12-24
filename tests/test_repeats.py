"""A repeated request is safe: the same booking comes back, not a second one or an error."""

from collections import Counter

import pytest

from tests.helpers import active_bookings, book_all_at_once, details

KEY = {"Idempotency-Key": "random-key-made-by-the-phone"}

with_and_without_a_key = pytest.mark.parametrize("headers", [KEY, {}], ids=["with a key", "without a key"])


@with_and_without_a_key
def test_sending_the_same_booking_twice_returns_the_same_booking(api, engine, headers):
    first = api.post("/bookings", json=details(), headers=headers)
    second = api.post("/bookings", json=details(), headers=headers)

    assert (first.status_code, second.status_code) == (201, 200)
    assert second.json() == first.json()
    assert len(active_bookings(engine)) == 1


@with_and_without_a_key
def test_20_copies_at_the_same_moment_make_one_booking(api, engine, headers):
    answers = book_all_at_once(api, engine, [{"json": details(), "headers": headers}] * 20)

    assert Counter(answer.status_code for answer in answers) == {201: 1, 200: 19}
    assert {answer.json()["id"] for answer in answers} == set(active_bookings(engine))
    assert len(active_bookings(engine)) == 1


def test_a_repeat_with_a_new_key_still_returns_the_same_booking(api, engine):
    first = api.post("/bookings", json=details(), headers=KEY)
    second = api.post("/bookings", json=details(), headers={"Idempotency-Key": "the-app-was-restarted"})

    assert second.status_code == 200
    assert second.json() == first.json()


@with_and_without_a_key
def test_a_repeat_that_arrives_after_the_visit_started_still_works(api, set_time, headers):
    first = api.post("/bookings", json=details(), headers=headers)
    set_time("2027-02-15T10:01")
    repeat = api.post("/bookings", json=details(), headers=headers)

    assert repeat.status_code == 200
    assert repeat.json() == first.json()


def test_the_same_key_for_a_different_booking_is_refused(api, engine):
    api.post("/bookings", json=details(), headers=KEY)
    other = api.post("/bookings", json=details(slot="2027-02-15T11:00"), headers=KEY)

    assert other.status_code == 422
    assert other.json()["error"]["code"] == "idempotency_key_reused"
    assert len(active_bookings(engine)) == 1


@pytest.mark.parametrize("change", [{"name": "Ravi Test"}, {"phone": "9000000002"}, {"service": "fridge"}])
def test_different_details_for_a_taken_slot_are_not_a_repeat(api, engine, change):
    api.post("/bookings", json=details())
    other = api.post("/bookings", json=details(**change))

    assert other.status_code == 409
    assert len(active_bookings(engine)) == 1
