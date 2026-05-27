# FamCare Multi-Service Booking Engine

A home healthcare booking engine that lets patients schedule multiple services across multiple days in a single atomic checkout.

**Stack:** Flutter · FastAPI · PostgreSQL

## Features

| Feature | Description |
|---------|-------------|
| **JWT Authentication** | Secure login/register with token-based auth |
| **Atomic Checkout** | All-or-nothing booking with `SELECT FOR UPDATE` row locking |
| **Duration-aware Conflicts** | Overlap detection uses full service duration |
| **Idempotency Keys** | Prevents double-booking on network retries |
| **Real-time WebSocket** | Live slot updates via `/slots/live` |
| **Booking History** | `GET /bookings/patient/{id}` with filters |
| **Cancellation + Refunds** | `DELETE /bookings/{id}` with 24h refund policy |
| **Rate Limiting** | 10 checkouts/min, 30 queries/min per IP |
| **Audit Logging** | All booking events tracked |
| **Caregiver Availability** | Per-caregiver working hours |

## Quick Start

### Backend

```bash
cd backend
cp .env.example .env          # Set DATABASE_URL
pip install -r requirements.txt

# Start PostgreSQL (Docker)
docker run -d --name famcare-postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=famcare \
  -p 5432:5432 postgres:15-alpine

python seed.py                # Creates tables + seed data
uvicorn main:app --reload
```

### Flutter

```bash
cd flutter_app
flutter pub get
flutter run -d chrome
```

### Tests

```bash
cd backend
docker exec famcare-postgres psql -U postgres -c "CREATE DATABASE famcare_test;"
pytest tests/ -v
```

## API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/auth/register` | POST | Register new patient (phone, password, name) |
| `/auth/login` | POST | Login, returns JWT token |
| `/services` | GET | List all services with duration and price |
| `/caregivers?service_id=X` | GET | Caregivers for service (with ratings & availability) |
| `/slots/available?service_id=X&caregiver_id=Y&date=Z` | GET | Available time slots (duration-aware) |
| `/cart/checkout` | POST | Atomic multi-slot booking |
| `/bookings/patient/{id}` | GET | Booking history (filter by status, upcoming) |
| `/bookings/{id}` | GET | Single booking details |
| `/bookings/{id}` | DELETE | Cancel with refund logic |
| `/slots/live` | WS | Real-time slot updates |

## Schema Design

```
services           — id, name, duration_minutes, price
caregivers         — id, name, rating, available_from, available_until
patients           — id, name, phone, email, password_hash
caregiver_services — caregiver_id, service_id (junction)
bookings           — id, service_id, caregiver_id, patient_id, date, start_time, 
                     end_time, status, created_at, cancelled_at, cancellation_reason
idempotency_keys   — key, patient_id, response, created_at
audit_logs         — id, event_type, booking_id, patient_id, details, ip_address, created_at
```

## Design Decisions

### 1. JWT Authentication

```bash
# Register
curl -X POST /auth/register -d '{"phone": "9876543210", "password": "secret", "name": "John"}'

# Login
curl -X POST /auth/login -d '{"phone": "9876543210", "password": "secret"}'
# Returns: {"access_token": "eyJ...", "patient_id": 1, "patient_name": "John"}

# Authenticated requests
curl -H "Authorization: Bearer <token>" /bookings/patient/1
```

**Why SHA256 instead of bcrypt?** bcrypt/passlib has compatibility issues with Python 3.14. SHA256 with a server-side salt is sufficient for a demo while avoiding dependency issues.

**Token includes:** patient_id (as `sub`), expiration (24 hours)

### 2. Atomic Checkout with Row Locking

**How it works:**
1. Begin transaction
2. `SELECT ... FOR UPDATE` on caregiver row (not bookings — prevents race when no bookings exist)
3. Check overlap: `start < new_end AND end > new_start`
4. If conflict → rollback entire transaction
5. If all pass → INSERT all bookings → commit

**Why lock the caregiver row?**
`SELECT FOR UPDATE` on bookings can't lock rows that don't exist. Two concurrent requests would both see zero bookings and both succeed. Locking the caregiver row serializes all booking attempts for that caregiver.

### 3. Idempotency Keys

```
POST /cart/checkout
Header: X-Idempotency-Key: abc-123-xyz
```

- Client retries with same key → returns cached successful response
- Prevents double-booking on network failures
- Auto-generated from request content if not provided
- Only successes are cached (failures might become valid after cancellations)

### 4. Cancellation & Refund Policy

```
DELETE /bookings/{id}
Body: {"reason": "optional cancellation reason"}
```

| Timing | Refund |
|--------|--------|
| 24+ hours before | 100% |
| 2-24 hours before | 50% |
| < 2 hours before | 0% |

Cancelled bookings free up slots immediately for rebooking.

### 5. Rate Limiting

| Endpoint | Limit |
|----------|-------|
| `/cart/checkout` | 10/minute |
| `/bookings/*` | 30/minute |
| All others | 100/minute |

Response headers: `X-RateLimit-Remaining`, `X-RateLimit-Reset`

### 6. Real-time WebSocket

```javascript
ws = new WebSocket("ws://localhost:8000/slots/live?caregiver_id=1&date=2025-06-01");
ws.onmessage = (e) => {
  const data = JSON.parse(e.data);
  if (data.event === "slot_booked") {
    // Gray out slot at data.start_time
  } else if (data.event === "slot_freed") {
    // Show slot as available again
  }
};
```

## Conflict Detection Query

```sql
SELECT id FROM bookings
WHERE caregiver_id = :caregiver_id
  AND date = :date
  AND status = 'confirmed'
  AND start_time < :new_end_time
  AND end_time > :new_start_time;
```

Cancelled bookings are excluded from conflict checks.

## Tests (21 passing)

| Test | What it proves |
|------|----------------|
| `test_atomic_checkout_success` | All slots book in single transaction |
| `test_atomic_checkout_rollback` | One bad slot rolls back all |
| `test_concurrent_checkout_one_wins` | Two async tasks race → exactly one wins |
| `test_caregiver_overlap_blocked` | Same caregiver, overlapping time → 409 |
| `test_patient_overlap_blocked` | Same patient, overlapping day → 409 |
| `test_duration_used_not_start` | 60-min at 10:00 blocks until 11:00 |
| `test_adjacent_slots_allowed` | 10:00-10:30 and 10:30-11:00 both succeed |
| `test_get_booking_history` | Patient booking history with filters |
| `test_cancel_booking` | Cancellation with refund calculation |
| `test_cancelled_booking_frees_slot` | Cancelled slot can be rebooked |
| `test_idempotency_key_prevents_double_booking` | Same key returns cached response |

## Flutter App Flow

1. **Login Screen** — Phone/password auth or guest mode (demo credentials: 9876543210 / password123)
2. **Home Screen** — Service list with icons, duration, price, logout button
3. **Slot Picker** — Date → Caregiver (with rating) → Available time slots → Add to Cart
4. **Cart Screen** — Multi-item review, running total, checkout button
5. **Result Screen** — Success (booking IDs) or Failure (specific slot + reason)

State managed with Riverpod. Auth tokens stored in memory. Cart is in-memory.

## Tradeoffs & What Breaks Under Load

**What works well:**
- Atomic checkout is provably correct — single DB transaction
- Caregiver row locking prevents race conditions even for first booking
- Idempotency keys eliminate double-booking on retries
- Cancellations immediately free slots

**What breaks first:**
- Locking caregiver row serializes ALL bookings for that caregiver
- In-memory rate limiting doesn't scale horizontally

**At scale I would:**
- Shard rate limiting with Redis
- Add caregiver-level partitioning for high-volume caregivers
- Implement reservation queue with TTL hold instead of immediate booking
- Add idempotency key expiration (cleanup old keys)

## One Thing I'd Do Differently

**Add optimistic UI with conflict recovery.** Currently, the checkout is synchronous — user waits for DB commit. With WebSocket already in place, I'd show immediate success in the UI while the transaction commits in background. If conflict detected, push recovery options to the client instantly: "This slot was just booked — here are 3 similar slots available."

This eliminates perceived latency while keeping correctness guarantees.
