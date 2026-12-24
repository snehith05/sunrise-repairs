"""Wrong input gets a clear error with the right status code, and never books anything."""

import json

import pytest
from sqlalchemy import event

from app import bookings
from tests.helpers import active_bookings, details

WRONG_BOOKINGS = {
    "name of only spaces": {"name": "   "},
    "name without letters": {"name": "12345"},
    "name too long": {"name": "x" * 81},
    "name is null": {"name": None},
    "name with a hidden character": {"name": "As\x00ha"},
    "phone too short": {"phone": "12345"},
    "phone too long": {"phone": "90000000011"},
    "phone with letters": {"phone": "90000abcde"},
    "phone starting with 5": {"phone": "5000000001"},
    "phone sent as a number": {"phone": 9000000001},
    "service we do not offer": {"service": "television"},
    "slot in words": {"slot": "tomorrow"},
    "slot on 30 February": {"slot": "2027-02-30T10:00"},
}

WRONG_DATES = {
    "not a date": "tomorrow",
    "day first": "15-02-2027",
    "30 February": "2027-02-30",
    "a bare number": "0",
    "in the past": "2027-02-11",
    "too far ahead": "2027-05-14",
}


@pytest.mark.parametrize("change", WRONG_BOOKINGS.values(), ids=WRONG_BOOKINGS)
def test_a_wrong_value_is_refused_and_named(api, engine, change):
    answer = api.post("/bookings", json=details(**change))

    assert answer.status_code == 422
    assert answer.json()["error"]["code"] == "invalid_input"
    assert list(answer.json()["error"]["fields"]) == list(change)
    assert active_bookings(engine) == []


def test_all_missing_fields_are_named_together(api):
    answer = api.post("/bookings", json={})

    assert answer.status_code == 422
    assert set(answer.json()["error"]["fields"]) == {"slot", "service", "name", "phone"}


@pytest.mark.parametrize("date", WRONG_DATES.values(), ids=WRONG_DATES)
def test_a_wrong_date_is_refused(api, date):
    answer = api.get("/slots", params={"date": date})

    assert answer.status_code == 422
    assert list(answer.json()["error"]["fields"]) == ["date"]


def test_the_date_is_required(api):
    assert api.get("/slots").json()["error"]["fields"] == {"date": "This is required."}


def test_a_body_that_is_not_json(api):
    answer = api.post("/bookings", content='{"slot": ', headers={"Content-Type": "application/json"})

    assert answer.status_code == 400
    assert answer.json()["error"]["code"] == "invalid_json"


def test_a_form_instead_of_json_explains_what_to_send(api):
    answer = api.post("/bookings", data=details())

    assert answer.status_code == 422
    assert "Content-Type: application/json" in answer.json()["error"]["fields"]["body"]


def test_half_an_emoji_in_the_name_does_not_crash_the_api(api):
    body = json.dumps(details(name="Asha \ud83d"))
    answer = api.post("/bookings", content=body, headers={"Content-Type": "application/json"})

    assert answer.status_code == 422


def test_a_blank_idempotency_key_is_refused(api):
    answer = api.post("/bookings", json=details(), headers={"Idempotency-Key": ""})

    assert answer.status_code == 422
    assert list(answer.json()["error"]["fields"]) == ["Idempotency-Key"]


@pytest.mark.parametrize("phone", ["+91 90000 00001", "919000000001", "09000000001", "90000-00001"])
def test_a_phone_number_can_be_written_in_the_usual_ways(api, phone):
    first = api.post("/bookings", json=details())
    same_person = api.post("/bookings", json=details(phone=phone))

    assert first.json()["phone"] == "+919000000001"
    assert same_person.json() == first.json()


def test_a_service_can_be_written_the_way_people_write_it(api):
    assert api.post("/bookings", json=details(service="Washing Machine")).json()["service"] == "washing_machine"


def test_unknown_addresses_and_methods_use_the_same_error_shape(api):
    assert api.get("/nothing-here").json()["error"]["code"] == "not_found"
    assert api.put("/slots").json()["error"]["code"] == "method_not_allowed"


def test_a_busy_database_asks_the_caller_to_try_again(api, engine):
    engine.dispose()  # so that new connections are made, which give up after 0.1 seconds
    event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA busy_timeout = 100"))

    with engine.connect() as someone_else:
        someone_else.exec_driver_sql("BEGIN IMMEDIATE")
        busy = api.post("/bookings", json=details())
    later = api.post("/bookings", json=details())

    assert (busy.status_code, busy.json()["error"]["code"]) == (503, "try_again")
    assert later.status_code == 201


def test_a_bug_of_ours_is_reported_as_ours(api, monkeypatch):
    monkeypatch.setattr(bookings, "free_slots", lambda *_: 1 / 0)
    answer = api.get("/slots", params={"date": "2027-02-15"})

    assert (answer.status_code, answer.json()["error"]["code"]) == (500, "server_error")
