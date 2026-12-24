"""Cancelling frees the slot, and cancelling again is harmless."""

from collections import Counter

from tests.helpers import active_bookings, book_all_at_once, details

KEY = {"Idempotency-Key": "random-key-made-by-the-phone"}


def test_a_cancelled_slot_can_be_booked_by_someone_else(api, engine):
    asha = api.post("/bookings", json=details()).json()
    cancelled = api.delete(f"/bookings/{asha['id']}")
    ravi = api.post("/bookings", json=details(name="Ravi Test", phone="9000000002"))

    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert ravi.status_code == 201
    assert active_bookings(engine) == [ravi.json()["id"]]


def test_cancelling_twice_gives_the_same_answer(api, set_time):
    booking = api.post("/bookings", json=details()).json()
    first = api.delete(f"/bookings/{booking['id']}")
    set_time("2027-02-12T09:30")
    second = api.delete(f"/bookings/{booking['id']}")

    assert second.status_code == 200
    assert second.json() == first.json()
    assert second.json()["cancelled_at"] == "2027-02-12T09:00:00+05:30"


def test_a_late_second_cancel_does_not_touch_the_next_customer(api, engine):
    asha = api.post("/bookings", json=details()).json()
    api.delete(f"/bookings/{asha['id']}")
    ravi = api.post("/bookings", json=details(name="Ravi Test", phone="9000000002")).json()
    api.delete(f"/bookings/{asha['id']}")

    assert active_bookings(engine) == [ravi["id"]]


def test_a_late_repeat_does_not_bring_a_cancelled_booking_back(api, engine):
    booking = api.post("/bookings", json=details(), headers=KEY).json()
    api.delete(f"/bookings/{booking['id']}")
    repeat = api.post("/bookings", json=details(), headers=KEY)

    assert repeat.status_code == 200
    assert (repeat.json()["id"], repeat.json()["status"]) == (booking["id"], "CANCELLED")
    assert active_bookings(engine) == []


def test_the_same_customer_can_book_the_slot_again_after_cancelling(api):
    first = api.post("/bookings", json=details(), headers=KEY).json()
    api.delete(f"/bookings/{first['id']}")
    again = api.post("/bookings", json=details(), headers={"Idempotency-Key": "a-new-key-for-a-new-booking"})

    assert again.status_code == 201
    assert again.json()["id"] != first["id"]


def test_a_refused_request_can_be_sent_again_once_the_slot_is_free(api):
    asha = api.post("/bookings", json=details()).json()
    ravi = {"json": details(name="Ravi Test", phone="9000000002"), "headers": KEY}

    assert api.post("/bookings", **ravi).status_code == 409
    api.delete(f"/bookings/{asha['id']}")
    assert api.post("/bookings", **ravi).status_code == 201


def test_a_freed_slot_is_also_sold_only_once(api, engine):
    booking = api.post("/bookings", json=details()).json()
    api.delete(f"/bookings/{booking['id']}")
    answers = book_all_at_once(
        api, engine, [{"json": details(name=f"Customer {n}", phone=f"90000000{n:02}")} for n in range(1, 21)]
    )

    assert Counter(answer.status_code for answer in answers) == {201: 1, 409: 19}


def test_cancelling_a_booking_that_does_not_exist(api):
    answer = api.delete("/bookings/not-a-real-id")

    assert answer.status_code == 404
    assert answer.json()["error"]["code"] == "booking_not_found"
