# FamCare Multi-Service Booking Engine

A home healthcare booking engine that lets patients schedule multiple services across multiple days in a single atomic checkout.

**Stack:** Flutter · FastAPI · PostgreSQL

## Quick Start

### Backend

```bash
cd backend
cp .env.example .env          # Set DATABASE_URL
pip install -r requirements.txt
createdb famcare
python seed.py                # Creates tables + seed data
uvicorn main:app --reload
```

### Flutter

```bash
cd flutter_app
flutter pub get
flutter run -d chrome         # or android/ios
```

## Schema Design

```
services       — id, name, duration_minutes, price
caregivers     — id, name
patients       — id, name, phone
caregiver_services — caregiver_id, service_id (junction)
bookings       — id, service_id, caregiver_id, patient_id, date, start_time, end_time
```

**Key:** `end_time` is computed from `start_time + services.duration_minutes` at insert time — never hardcoded.

## Design Decision: Atomic Checkout

### What I chose: DB Transaction with SELECT FOR UPDATE

**How it works:**

1. Begin a single PostgreSQL transaction
2. For each slot, SELECT caregiver's bookings FOR UPDATE (row-level lock)
3. Run overlap check using full duration (`start < new_end AND end > new_start`)
4. If any fails → exception → rollback entire transaction
5. If all pass → INSERT all → commit

**Why not optimistic locking?**

Booking slots are high-contention resources. Two patients can simultaneously try the same caregiver/time. With optimistic locking, both read the same version, both pass validation, then one fails at commit — requiring retry loops and handling thundering herd. `SELECT FOR UPDATE` serializes access cleanly at DB level.

**Why not Redis locks?**

Would work, but adds infra. PostgreSQL is already the source of truth — keep consistency in the same layer.

## Conflict Detection Query

```sql
SELECT id FROM bookings
WHERE caregiver_id = :caregiver_id
  AND date = :date
  AND start_time < :new_end_time
  AND end_time > :new_start_time
FOR UPDATE;
```

The overlap condition catches all cases: full overlap, partial overlap. Adjacent slots (end = start) are allowed.

## API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/services` | GET | List all services |
| `/caregivers?service_id=X` | GET | Caregivers for service |
| `/slots/available?service_id=X&caregiver_id=Y&date=Z` | GET | Available time slots |
| `/cart/checkout` | POST | Atomic multi-slot booking |

### Failure Response (409)

```json
{
  "detail": {
    "status": "failed",
    "failed_item": {"service_id": 3, "date": "2025-06-02", "start_time": "15:00:00"},
    "reason": "Caregiver is not available at 15:00 on 2025-06-02"
  }
}
```

## Tests

```bash
cd backend
createdb famcare_test
pytest tests/ -v
```

| Test | What it proves |
|------|----------------|
| `test_atomic_checkout_success` | All slots book in single transaction |
| `test_atomic_checkout_rollback` | One bad slot rolls back all |
| `test_caregiver_overlap_blocked` | Same caregiver, overlapping time → 409 |
| `test_patient_overlap_blocked` | Same patient, overlapping day → 409 |
| `test_duration_used_not_start` | 60-min at 10:00 blocks until 11:00 |
| `test_adjacent_slots_allowed` | 10:00-10:30 and 10:30-11:00 both succeed |
| `test_concurrent_checkout` | Two async tasks race → exactly one wins |

## Flutter App Flow

1. **Home Screen** — Select a service from the list
2. **Slot Picker** — Pick date → caregiver → available time slot → "Add to Cart"
3. **Cart Screen** — Review items, see total, remove items, "Checkout"
4. **Result Screen** — Success (shows booking IDs) or Failure (shows which slot failed and why)

State managed with Riverpod. Cart is in-memory (no persistence needed).

## Tradeoffs & What Breaks Under Load

**What works well:**
- Atomic checkout is provably correct — single DB transaction, no distributed state
- Overlap logic handles all interval cases correctly
- Failure response gives UI exactly what it needs to show a clear error

**What breaks first:**
- `SELECT FOR UPDATE` serializes writes per caregiver. Under high concurrent load, this becomes a bottleneck.

**At scale I would:**
- Shard by caregiver or use a reservation queue with TTL hold
- Add idempotency keys to prevent double-submit
- Add caregiver availability windows to the schema

## Questions I Would Ask

- **Who wins concurrent booking?** First DB commit wins; loser gets 409 with specific slot.
- **Can duration change after booking?** `end_time` stored at booking time — changes don't affect existing.
- **Does patient pick caregiver?** Yes, per Flutter spec.
- **Partial cart failure?** Full rollback always — per the "no partial bookings" constraint.
- **Price source?** Fixed per service in `services` table.
