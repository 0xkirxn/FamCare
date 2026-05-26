# FamCare Multi-Service Booking Engine — Design Spec

## Overview

A home healthcare booking engine that lets patients schedule multiple services across multiple days in a single atomic checkout.

**Stack:** Flutter + FastAPI + PostgreSQL  
**Timeline:** 2 days  
**Focus:** Correctness over polish

---

## Database Schema

```sql
services (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    duration_minutes INTEGER NOT NULL,
    price DECIMAL(10,2) NOT NULL
);

caregivers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

patients (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    phone VARCHAR(20)
);

caregiver_services (
    caregiver_id INTEGER REFERENCES caregivers(id),
    service_id INTEGER REFERENCES services(id),
    PRIMARY KEY (caregiver_id, service_id)
);

bookings (
    id SERIAL PRIMARY KEY,
    service_id INTEGER REFERENCES services(id) NOT NULL,
    caregiver_id INTEGER REFERENCES caregivers(id) NOT NULL,
    patient_id INTEGER REFERENCES patients(id) NOT NULL,
    date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_bookings_caregiver_date ON bookings(caregiver_id, date);
CREATE INDEX idx_bookings_patient_date ON bookings(patient_id, date);
```

**Key decisions:**
- `end_time` stored at insert time (computed from `start_time + service.duration_minutes`)
- `caregiver_services` junction supports "caregiver pool per service"
- Indexes optimize conflict queries

---

## Backend API

### Structure

```
backend/
├── main.py
├── database.py
├── models.py
├── schemas.py
├── routers/
│   ├── services.py
│   ├── caregivers.py
│   ├── slots.py
│   └── checkout.py
├── services/
│   └── booking_service.py
├── tests/
│   ├── conftest.py
│   ├── test_checkout.py
│   ├── test_conflicts.py
│   └── test_concurrent.py
├── alembic/
├── requirements.txt
└── .env.example
```

### Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/services` | GET | List all services |
| `/caregivers` | GET | Caregivers for a service (`?service_id=X`) |
| `/slots/available` | GET | Available slots (`?service_id=X&caregiver_id=Y&date=Z`) |
| `/cart/checkout` | POST | Atomic multi-slot booking |

### Slot Availability Logic

1. Generate all 15-min slots for operating hours (08:00–20:00)
2. Fetch caregiver's existing bookings for the date
3. Filter out slots where `slot_start + service_duration` overlaps any booking
4. Return available slots

### Atomic Checkout (SELECT FOR UPDATE)

```python
async def atomic_checkout(patient_id: int, items: list[CartItem]):
    async with db.begin():
        for item in items:
            service = await get_service(item.service_id)
            new_end = item.start_time + timedelta(minutes=service.duration_minutes)
            
            # Lock caregiver's bookings
            existing = await db.execute(
                select(Booking)
                .where(Booking.caregiver_id == item.caregiver_id)
                .where(Booking.date == item.date)
                .with_for_update()
            )
            
            # Check caregiver overlap
            for booking in existing.scalars():
                if booking.start_time < new_end and booking.end_time > item.start_time:
                    raise ConflictError(item, f"Caregiver not available at {item.start_time}")
            
            # Check patient overlap
            patient_bookings = await db.execute(
                select(Booking)
                .where(Booking.patient_id == patient_id)
                .where(Booking.date == item.date)
            )
            for booking in patient_bookings.scalars():
                if booking.start_time < new_end and booking.end_time > item.start_time:
                    raise ConflictError(item, f"You have another service at this time")
        
        # All checks passed — insert all
        for item in items:
            db.add(Booking(
                service_id=item.service_id,
                caregiver_id=item.caregiver_id,
                patient_id=patient_id,
                date=item.date,
                start_time=item.start_time,
                end_time=new_end,
            ))
```

**Why SELECT FOR UPDATE over optimistic locking:**
- Booking slots are high-contention resources
- Optimistic locking would require retry loops under concurrent load
- PostgreSQL handles serialization cleanly at DB level

### Conflict Detection Query

```sql
SELECT id FROM bookings
WHERE caregiver_id = :caregiver_id
  AND date = :date
  AND start_time < :new_end_time
  AND end_time > :new_start_time
FOR UPDATE;
```

The condition `start < new_end AND end > new_start` is the standard interval overlap check.

### Error Response

```json
{
  "status": "failed",
  "failed_item": {
    "service_id": 3,
    "date": "2025-06-02",
    "start_time": "15:00"
  },
  "reason": "Caregiver 4 is not available at 15:00 on 2025-06-02"
}
```

---

## Flutter App

### Structure

```
flutter_app/
├── lib/
│   ├── main.dart
│   ├── models/
│   │   ├── service.dart
│   │   ├── caregiver.dart
│   │   ├── slot.dart
│   │   ├── cart_item.dart
│   │   └── checkout_result.dart
│   ├── providers/
│   │   ├── services_provider.dart
│   │   ├── caregivers_provider.dart
│   │   ├── slots_provider.dart
│   │   ├── cart_provider.dart
│   │   └── checkout_provider.dart
│   ├── screens/
│   │   ├── home_screen.dart
│   │   ├── slot_picker_screen.dart
│   │   ├── cart_screen.dart
│   │   └── result_screen.dart
│   ├── widgets/
│   │   ├── service_card.dart
│   │   ├── slot_grid.dart
│   │   └── cart_item_tile.dart
│   └── services/
│       └── api_service.dart
└── pubspec.yaml
```

### User Flow

1. **Home Screen** — Select a service
2. **Slot Picker** — Pick date → caregiver → available time slot → "Add to Cart"
3. **Cart Screen** — Review items, see total, remove items, "Checkout"
4. **Result Screen** — Success (confirmation) or Failure (which slot, why)

### State Management (Riverpod)

| Provider | Type | Purpose |
|----------|------|---------|
| `servicesProvider` | FutureProvider | Fetch all services |
| `caregiversProvider(serviceId)` | FutureProvider.family | Caregivers for service |
| `availableSlotsProvider(params)` | FutureProvider.family | Available slots |
| `cartProvider` | StateNotifierProvider | Cart state |
| `checkoutProvider` | AsyncNotifierProvider | Checkout action |

### Failure Handling

Result screen displays:
- Which service failed
- Which date and time
- Why (reason from API)
- "Modify Cart" button to go back

---

## Testing

| Test | Purpose |
|------|---------|
| `test_atomic_checkout_success` | All slots book in single transaction |
| `test_atomic_checkout_rollback` | If slot 3 fails, slots 1+2 NOT in DB |
| `test_caregiver_overlap_blocked` | Same caregiver, overlapping time → 409 |
| `test_patient_overlap_blocked` | Same patient, same day overlap → 409 |
| `test_duration_used_not_start` | 60-min at 10:00 blocks 10:15, 10:30, 10:45 |
| `test_adjacent_slots_allowed` | 10:00-10:30 and 10:30-11:00 both succeed |
| `test_concurrent_checkout` | Two threads race → exactly one wins |

---

## What Breaks Under Load

- `SELECT FOR UPDATE` serializes writes per caregiver
- At scale: shard by caregiver or use reservation queue with TTL hold

---

## Timeline

| Phase | Duration | Focus |
|-------|----------|-------|
| Day 1 AM | 3h | Schema + FastAPI + core endpoints |
| Day 1 PM | 4h | Checkout logic + all tests |
| Day 2 AM | 3h | Flutter app (all screens) |
| Day 2 PM | 3h | Polish, README, final test |
