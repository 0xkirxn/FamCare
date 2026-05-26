# FamCARE Multi-Service Bulk Scheduler — README Plan

> This is your README blueprint. Write the actual README *after* you build, using this as the skeleton. Every section here is what the evaluator said they "actually care about."

---

## 1. Project Overview (2–3 lines)

State what it does: a home healthcare booking engine that lets patients schedule multiple services across multiple days in a single atomic checkout.

Mention the stack upfront: Flutter · FastAPI · PostgreSQL.

---

## 2. Quick Start

```bash
# Backend
cd backend
cp .env.example .env          # fill DB URL
pip install -r requirements.txt
alembic upgrade head           # or psql -f schema.sql
uvicorn main:app --reload

# Flutter
cd flutter_app
flutter pub get
flutter run
```

Keep this minimal. It must work first try on a clean machine.

---

## 3. Schema Design

Show the actual SQL or Alembic-generated schema. Explain every table.

```
services       — id, name, duration_minutes, price_per_slot
caregivers     — id, name
bookings       — id, service_id, caregiver_id, patient_id, date, start_time, end_time
                 (end_time = start_time + duration from services table — NEVER hardcoded)
cart_sessions  — optional, for grouping a checkout batch
```

**Key call-out:** `end_time` is always derived from `services.duration_minutes`, computed at insert time. This directly answers the "no hardcoded durations" constraint.

---

## 4. Design Decision: Atomic Checkout

**This is the #1 thing they will grill you on. Write it clearly.**

### What I chose: DB Transaction with SELECT FOR UPDATE (row-level locking)

**How it works:**

1. Begin a single PostgreSQL transaction.
2. For each slot in the cart, SELECT the caregiver's bookings FOR UPDATE (locks those rows).
3. Run overlap check using full duration (start_time to end_time) — not just start_time.
4. If any check fails → raise exception → rollback entire transaction.
5. If all pass → INSERT all bookings → commit.

**Why not optimistic locking?**

Optimistic locking (version column + retry) works well for low-conflict scenarios. But a booking slot is a high-contention resource — two patients can simultaneously try to book the same caregiver. With optimistic locking, both read the same version, both compute "no conflict," then one fails at commit. You'd need a retry loop, and under concurrent load you get a thundering herd. `SELECT FOR UPDATE` serializes access at the DB level cleanly without retry complexity.

**Why not application-level locking (Redis)?**

Would work, but adds infra dependency. PostgreSQL is already the source of truth — keep the consistency guarantee in the same layer.

---

## 5. Conflict Detection Logic

**Show the actual query. This is explicitly asked for in the evaluation criteria.**

```sql
-- Caregiver conflict check
SELECT id FROM bookings
WHERE caregiver_id = :caregiver_id
  AND date = :date
  AND start_time < :new_end_time
  AND end_time > :new_start_time
FOR UPDATE;
```

```sql
-- Patient conflict check (same day, overlapping services)
SELECT id FROM bookings
WHERE patient_id = :patient_id
  AND date = :date
  AND start_time < :new_end_time
  AND end_time > :new_start_time;
```

The overlap condition `start_time < new_end AND end_time > new_start` is the standard interval overlap check. It catches all cases: full overlap, partial overlap, back-to-back (which is allowed since end = start is not `<`).

---

## 6. API Endpoints

### GET /slots/available

```
Query params: service_id, date
Returns: list of available 15-min-aligned start times
Logic: generate all slots for the day, subtract already-booked caregiver slots
```

### POST /cart/checkout

```json
{
  "patient_id": 1,
  "items": [
    {"service_id": 1, "caregiver_id": 2, "date": "2025-06-01", "start_time": "10:00"},
    {"service_id": 3, "caregiver_id": 4, "date": "2025-06-02", "start_time": "15:00"}
  ]
}
```

**Success response (200):**
```json
{ "status": "confirmed", "booking_ids": [101, 102] }
```

**Failure response (409 Conflict):**
```json
{
  "status": "failed",
  "failed_item": { "service_id": 3, "date": "2025-06-02", "start_time": "15:00" },
  "reason": "Caregiver 4 is not available at 15:00 on 2025-06-02"
}
```

The failure payload structure directly feeds the Flutter UI error state.

---

## 7. Flutter App Flow

Three screens:

1. **Service + Date + Slot Picker** — user picks service → date → available slot (from GET /slots/available). "Add to Cart" appends to local Riverpod state.
2. **Cart Screen** — lists all items with service, date, slot, price. Shows running total. Remove button per item. Confirm button.
3. **Outcome Screen** — two states:
   - ✓ Success: "Booking confirmed!" with summary of all booked slots
   - ✗ Failure: "Booking failed" + which specific slot caused it + why (using `failed_item.reason` from API)

State managed with Riverpod. No local persistence needed — cart is in-memory.

---

## 8. Tests

```bash
cd backend
pytest tests/ -v
```

Tests cover:

- `test_atomic_checkout_success` — all slots book correctly
- `test_atomic_checkout_rollback` — one bad slot rolls back all others
- `test_caregiver_overlap_blocked` — same caregiver, overlapping time rejected
- `test_patient_overlap_blocked` — same patient, overlapping services same day rejected
- `test_duration_used_not_start_time` — 60-min slot at 10am blocks 10:00–11:00, not just 10:00
- `test_concurrent_checkout` — two requests for same slot; exactly one succeeds (uses threading)

---

## 9. Tradeoffs & What I Would Do Differently

**What works well:**
- Atomic checkout is provably correct — single DB transaction, no distributed state
- Overlap logic handles all interval cases correctly
- Failure response gives the UI exactly what it needs to show a clear error

**Known limitations:**
- No caregiver auto-assignment — patient must pick caregiver manually
- No retry mechanism — if checkout fails, user must modify cart and try again
- Slot availability doesn't account for caregiver working hours or breaks

**What breaks first under load:**
- `SELECT FOR UPDATE` on the bookings table creates a serial bottleneck under high concurrent checkout. At scale, you'd shard by caregiver or use a queue-based slot reservation with TTL (like a 5-min hold before confirm).

**With more time I would:**
- Add a slot reservation/hold system (reserve → confirm in 2 steps)
- Add caregiver availability windows to the schema
- Build a proper admin panel for caregiver management
- Add idempotency keys on checkout to prevent double-submit

---

## 10. Questions I Would Ask Before Starting (Slide 8 answers)

The assignment explicitly said *not asking these is a signal*. Document that you thought about them:

- **Who wins concurrent booking?** I assumed first DB commit wins; the loser gets a 409 with the specific slot that failed.
- **Can service duration change after booking?** I store `end_time` at booking time so duration changes don't retroactively affect existing bookings.
- **Does the patient pick the caregiver?** Yes, per the Flutter spec ("caregiver_id" in the cart item).
- **Partial cart failure?** Full rollback always — per the "no partial bookings" constraint.
- **Price source?** Fixed per service, stored in the `services` table.

---

## Notes for Writing the Actual README

- Keep it under 600 words total outside of code blocks — evaluators skim
- Bold the key decisions (atomic, overlap query, failure payload)
- The "what breaks first under load" question is a hidden gem — most candidates skip it; you won't
- Every test name should describe the scenario, not the function (`test_caregiver_overlap_blocked` not `test_booking_logic_2`)
