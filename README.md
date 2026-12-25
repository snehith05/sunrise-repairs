# Sunrise Repairs booking API

This is my Round 2 backend task for DoItForMe Inner Circle: a booking API for a made-up repair shop in Pune. You can list the free slots for a date, book one, and cancel it. A slot can't be sold twice, even when 20 requests for it arrive at the same moment.

**Recording (just under 3 minutes):** the API working, the 20-request test, and the code I am most sure about. GitHub starts the player muted, so please turn the sound on.

https://github.com/user-attachments/assets/47c7398f-8767-4c7f-80dd-23531b6d18a0

## Run it

You need Python 3.10 or newer, and an internet connection the first time. On Ubuntu and Debian you may also need `sudo apt install python3-venv`.

| | Windows | macOS and Linux |
|---|---|---|
| Run the API | `python run.py` | `python3 run.py` |
| Run the tests | `python run.py test` | `python3 run.py test` |

The first run takes about a minute, because it installs the packages into a private `.venv` folder.

When the API is running, open http://127.0.0.1:8000 to try it in the browser (this page needs internet), or use the commands below. If port 8000 is busy, add `--port 8001`. Bookings are kept in `sunrise.db`. To start with an empty diary, stop the API and delete that file.

**Where the tests have passed:** GitHub is set up to run them after every push, as six jobs: Windows, Linux and macOS, each with Python 3.10 and 3.14. All six passed for `5186082`, the last commit that changed the code ([results](https://github.com/snehith05/sunrise-repairs/actions/runs/51515441257)). Later commits only change this README. For some of those, the macOS job with Python 3.14 never started on the first try, because GitHub had no free Mac. The other five jobs passed ([all runs](https://github.com/snehith05/sunrise-repairs/actions)).

## The three actions

The shop makes one visit at a time. Visits start every hour from 10:00 to 17:00, Monday to Saturday, in Pune time, and can be booked up to 90 days ahead. The brief doesn't say what a slot is, so I went with these hours.

The examples use Monday 15 February 2027. Any other working day in the next 90 days works too.

### 1. List the free slots for a date

```bash
curl "http://127.0.0.1:8000/slots?date=2027-02-15"
```

`200 OK`

```json
{
  "date": "2027-02-15",
  "closed": false,
  "free_slots": [
    "2027-02-15T10:00", "2027-02-15T11:00", "2027-02-15T12:00", "2027-02-15T13:00",
    "2027-02-15T14:00", "2027-02-15T15:00", "2027-02-15T16:00", "2027-02-15T17:00"
  ]
}
```

### 2. Book a slot

Send one of the slots from the list. The service is `ac`, `fridge`, `washing_machine` or `geyser`.

```bash
curl -X POST http://127.0.0.1:8000/bookings \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: 7f9c2ba4-e88f-4a9d-8e07-3c1c1a3f5d10" \
  -d '{"slot": "2027-02-15T10:00", "service": "ac", "name": "Asha Test", "phone": "9000000001"}'
```

`201 Created`

```json
{
  "id": "134c3588-2d36-4c3c-ad86-15e43bc7f020",
  "slot": "2027-02-15T10:00",
  "service": "ac",
  "name": "Asha Test",
  "phone": "+919000000001",
  "status": "BOOKED",
  "created_at": "2026-12-24T10:30:30+05:30",
  "cancelled_at": null
}
```

Run the same command again and you get the same booking back, with `200 OK`. The `Idempotency-Key` header is optional ([more below](#when-the-same-booking-is-sent-twice)).

### 3. Cancel a booking

Use the `id` from your own booking.

```bash
curl -X DELETE http://127.0.0.1:8000/bookings/134c3588-2d36-4c3c-ad86-15e43bc7f020
```

`200 OK`

```json
{
  "id": "134c3588-2d36-4c3c-ad86-15e43bc7f020",
  "slot": "2027-02-15T10:00",
  "service": "ac",
  "name": "Asha Test",
  "phone": "+919000000001",
  "status": "CANCELLED",
  "created_at": "2026-12-24T10:30:30+05:30",
  "cancelled_at": "2026-12-24T10:30:32+05:30"
}
```

<details>
<summary>The same three requests in Windows PowerShell</summary>

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/slots?date=2027-02-15" | ConvertTo-Json

$body = '{"slot": "2027-02-15T10:00", "service": "ac", "name": "Asha Test", "phone": "9000000001"}'
$booking = Invoke-RestMethod "http://127.0.0.1:8000/bookings" -Method Post -ContentType "application/json" -Body $body
$booking | ConvertTo-Json

Invoke-RestMethod "http://127.0.0.1:8000/bookings/$($booking.id)" -Method Delete | ConvertTo-Json
```

</details>

## How one slot gets only one booking

**Where it is stopped:** in the database, by a unique index called `one_active_booking_per_slot` in [app/database.py](app/database.py). It allows one active booking per slot and ignores cancelled ones, so cancelling frees the slot.

**Why it holds when requests arrive together:** the code never asks "is this slot free?" before booking, because another request could take the slot in between. It just tries to insert the booking. SQLite has one write lock, so only one request can write at a time and the others wait. Checking the index is part of the write, so nothing can happen between the check and the booking. The first request to get the lock takes the slot, and that is not always the first one that arrived. Every other customer is refused with a `409`.

**How the test proves it:** [tests/test_one_slot_one_booking.py](tests/test_one_slot_one_booking.py) sends 20 requests from 20 different customers to a running server. Starting them together is not enough, because some would finish before others begin. So the test stops each one just before its INSERT, waits until all 20 are there, and then releases them. One gets `201` and 19 get `409`.

A second test removes the index and sends the same 20 requests. All 20 succeed. That shows the first test passes because of the index, and not by luck.

**What the tests don't cover:** they run one server process, which handles the 20 requests in 20 threads. They don't test several server processes sharing one database. The index should hold there too, because it is in the database and not in the server's memory, but these tests don't prove it.

To try this by hand, give every request a different name or phone. Identical requests count as repeats.

## When the same booking is sent twice

The customer gets the same booking back, with `200` instead of `201`. There are two ways to recognise a repeat:

- **With an `Idempotency-Key` header.** The phone makes one random key per booking and sends it again with every retry. The key is saved on the booking itself.
- **Without one, or with a new key.** The same slot, service, name and phone count as a repeat while the booking is active. So a retry is safe even if the phone sends no key, but the price is privacy: anyone who sends the same details gets the booking back too ([more below](#what-is-missing)).

The tests also send 20 copies at the same moment, with the same key and with no key. Each time there is one booking, and all 20 get it.

## What the caller gets back

| What happened | Status | `code` |
|---|---|---|
| The slot is booked | 201 | |
| The same booking was sent again | 200 | |
| The booking is cancelled, or was cancelled before | 200 | |
| The body is not valid JSON | 400 | `invalid_json` |
| There is no booking with this id | 404 | `booking_not_found` |
| Someone else has the slot | 409 | `slot_taken` |
| A value is missing or wrong, or the shop has no such slot | 422 | `invalid_input` |
| The key was already used for a different booking | 422 | `idempotency_key_reused` |
| The database is too busy to answer | 503 | `try_again` |

Every error in this table has the same shape, and wrong values are named:

```json
{
  "error": {
    "code": "invalid_input",
    "message": "Some details are missing or not valid.",
    "fields": {
      "phone": "Send an Indian mobile number: 10 digits, starting with 6, 7, 8 or 9."
    }
  }
}
```

## What is missing

- There is no login, so bookings are not private. If a stranger sends a customer's details, the API takes it for a repeat and returns the booking with its id, even if the customer used a key. With the id, they can cancel it. The exact name and phone number are enough, because the slot and service can be found by trying. I accepted this because the brief wants a repeat to return the same booking, and without a login the API can't tell the customer's phone from a stranger's. A real shop would need a login or a code sent by SMS.
- There is no address. A home visit needs one, but the brief asks only for service, name and phone, so the shop would have to call.
- The shop's staff can't see the day's bookings through the API.
- Each slot takes one visit, even if the shop has two technicians.
- The opening hours are fixed in `app/slots.py`, and holidays can't be marked.
- A visit can still be cancelled after its time has passed.
- You can't move a booking. You cancel it and book again.
- There is no SMS or WhatsApp confirmation.
- If a repeat has no `Idempotency-Key`, or a new one, and arrives after the booking was cancelled, it books the slot again. With the same key it doesn't.
- It is built to run as one server. SQLite lets one request write at a time, so when many arrive together, some have to wait. For several servers I would move to PostgreSQL, which has the same kind of index. The code would need changes for that, and it has only been run with SQLite.
- There is no limit on how many requests one caller can send.

## Time and AI use

**Time spent:** about 9–10 hours of work, spread over about 22 hours after I pressed Start, with breaks and a night's sleep in between.

**ChatGPT** helped me make the first plan before the timer started, and I discussed the architecture with it. That plan had PostgreSQL, Redis and five tables, and it already had the unique index that stops double booking. After the code was written, ChatGPT helped me review the implementation and this README, and decide what to correct. It also helped me prepare prompts and instructions for Claude Code, including the ones for those corrections.

**Claude Code (Claude Opus 5.6)** did most of the work. Before the timer started, it reviewed that plan and tried other designs in throwaway experiments, which led to this smaller design with SQLite and one table. Then it wrote the code, the tests and this README, ran the tests, and reviewed the finished project. It also explained the code to me and helped me prepare and edit the recording.

**My part:** I directed the work, made the decisions and reviewed the output. I asked for the first plan to be challenged before any code was written, went ahead with the smaller design, kept the work to the rules of the brief, and decided the final scope and what to correct after the review.

**Other AI tools:** I used no AI tools other than ChatGPT and Claude Code (Claude Opus 5.6).
