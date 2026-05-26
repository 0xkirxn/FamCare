# FamCare Booking Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a home healthcare booking engine with atomic multi-slot checkout, duration-aware conflict detection, and clear failure handling.

**Architecture:** FastAPI backend with PostgreSQL using SELECT FOR UPDATE for atomic transactions. Flutter frontend with Riverpod state management. TDD approach throughout.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy 2.0, PostgreSQL, pytest, Flutter 3.x, Riverpod

---

## File Structure

```
famcare/
├── backend/
│   ├── main.py                    # FastAPI app entry point
│   ├── database.py                # SQLAlchemy engine + session
│   ├── models.py                  # ORM models
│   ├── schemas.py                 # Pydantic schemas
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── services.py            # GET /services
│   │   ├── caregivers.py          # GET /caregivers
│   │   ├── slots.py               # GET /slots/available
│   │   └── checkout.py            # POST /cart/checkout
│   ├── services/
│   │   ├── __init__.py
│   │   └── booking_service.py     # Atomic checkout logic
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py            # pytest fixtures
│   │   ├── test_services.py
│   │   ├── test_caregivers.py
│   │   ├── test_slots.py
│   │   ├── test_checkout.py
│   │   ├── test_conflicts.py
│   │   └── test_concurrent.py
│   ├── seed.py                    # Seed data script
│   ├── requirements.txt
│   ├── .env.example
│   └── schema.sql                 # Raw SQL for reference
├── flutter_app/
│   ├── lib/
│   │   ├── main.dart
│   │   ├── config.dart
│   │   ├── models/
│   │   │   ├── service.dart
│   │   │   ├── caregiver.dart
│   │   │   ├── slot.dart
│   │   │   ├── cart_item.dart
│   │   │   └── checkout_result.dart
│   │   ├── services/
│   │   │   └── api_service.dart
│   │   ├── providers/
│   │   │   ├── services_provider.dart
│   │   │   ├── caregivers_provider.dart
│   │   │   ├── slots_provider.dart
│   │   │   ├── cart_provider.dart
│   │   │   └── checkout_provider.dart
│   │   ├── screens/
│   │   │   ├── home_screen.dart
│   │   │   ├── slot_picker_screen.dart
│   │   │   ├── cart_screen.dart
│   │   │   └── result_screen.dart
│   │   └── widgets/
│   │       ├── service_card.dart
│   │       ├── slot_grid.dart
│   │       └── cart_item_tile.dart
│   └── pubspec.yaml
└── README.md
```

---

## Task 1: Backend Project Setup

**Files:**
- Create: `backend/requirements.txt`
- Create: `backend/.env.example`
- Create: `backend/database.py`
- Create: `backend/main.py`

- [ ] **Step 1: Create requirements.txt**

```
fastapi==0.111.0
uvicorn[standard]==0.30.1
sqlalchemy[asyncio]==2.0.30
asyncpg==0.29.0
pydantic==2.7.3
pydantic-settings==2.3.1
python-dotenv==1.0.1
pytest==8.2.2
pytest-asyncio==0.23.7
httpx==0.27.0
```

- [ ] **Step 2: Create .env.example**

```
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/famcare
```

- [ ] **Step 3: Create database.py**

```python
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/famcare"

    class Config:
        env_file = ".env"


settings = Settings()

engine = create_async_engine(settings.database_url, echo=True)
async_session = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with async_session() as session:
        yield session
```

- [ ] **Step 4: Create main.py**

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="FamCare Booking API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}
```

- [ ] **Step 5: Verify setup**

Run: `cd backend && pip install -r requirements.txt && uvicorn main:app --reload`
Expected: Server starts, `http://localhost:8000/health` returns `{"status": "ok"}`

- [ ] **Step 6: Commit**

```bash
git add backend/
git commit -m "feat: backend project setup with FastAPI + SQLAlchemy"
```

---

## Task 2: Database Models

**Files:**
- Create: `backend/models.py`
- Create: `backend/schema.sql`

- [ ] **Step 1: Create models.py with all ORM models**

```python
from datetime import date, time, datetime
from decimal import Decimal
from sqlalchemy import ForeignKey, String, Integer, Numeric, Date, Time, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    duration_minutes: Mapped[int] = mapped_column(Integer)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    caregivers: Mapped[list["Caregiver"]] = relationship(
        secondary="caregiver_services", back_populates="services"
    )


class Caregiver(Base):
    __tablename__ = "caregivers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))

    services: Mapped[list["Service"]] = relationship(
        secondary="caregiver_services", back_populates="caregivers"
    )
    bookings: Mapped[list["Booking"]] = relationship(back_populates="caregiver")


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)

    bookings: Mapped[list["Booking"]] = relationship(back_populates="patient")


class CaregiverService(Base):
    __tablename__ = "caregiver_services"

    caregiver_id: Mapped[int] = mapped_column(ForeignKey("caregivers.id"), primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), primary_key=True)


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    caregiver_id: Mapped[int] = mapped_column(ForeignKey("caregivers.id"))
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"))
    date: Mapped[date] = mapped_column(Date)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    service: Mapped["Service"] = relationship()
    caregiver: Mapped["Caregiver"] = relationship(back_populates="bookings")
    patient: Mapped["Patient"] = relationship(back_populates="bookings")

    __table_args__ = (
        Index("idx_bookings_caregiver_date", "caregiver_id", "date"),
        Index("idx_bookings_patient_date", "patient_id", "date"),
    )
```

- [ ] **Step 2: Create schema.sql for reference**

```sql
-- FamCare Database Schema
-- Run: psql -U postgres -d famcare -f schema.sql

CREATE TABLE IF NOT EXISTS services (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    duration_minutes INTEGER NOT NULL,
    price NUMERIC(10,2) NOT NULL
);

CREATE TABLE IF NOT EXISTS caregivers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS patients (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    phone VARCHAR(20)
);

CREATE TABLE IF NOT EXISTS caregiver_services (
    caregiver_id INTEGER REFERENCES caregivers(id) ON DELETE CASCADE,
    service_id INTEGER REFERENCES services(id) ON DELETE CASCADE,
    PRIMARY KEY (caregiver_id, service_id)
);

CREATE TABLE IF NOT EXISTS bookings (
    id SERIAL PRIMARY KEY,
    service_id INTEGER NOT NULL REFERENCES services(id),
    caregiver_id INTEGER NOT NULL REFERENCES caregivers(id),
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_bookings_caregiver_date ON bookings(caregiver_id, date);
CREATE INDEX IF NOT EXISTS idx_bookings_patient_date ON bookings(patient_id, date);
```

- [ ] **Step 3: Commit**

```bash
git add backend/models.py backend/schema.sql
git commit -m "feat: add SQLAlchemy models and raw SQL schema"
```

---

## Task 3: Pydantic Schemas

**Files:**
- Create: `backend/schemas.py`

- [ ] **Step 1: Create all request/response schemas**

```python
from datetime import date, time
from decimal import Decimal
from pydantic import BaseModel


# Service schemas
class ServiceResponse(BaseModel):
    id: int
    name: str
    duration_minutes: int
    price: Decimal

    class Config:
        from_attributes = True


# Caregiver schemas
class CaregiverResponse(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True


# Slot schemas
class SlotResponse(BaseModel):
    start_time: time
    end_time: time


class AvailableSlotsResponse(BaseModel):
    service_id: int
    caregiver_id: int
    date: date
    slots: list[SlotResponse]


# Checkout schemas
class CartItem(BaseModel):
    service_id: int
    caregiver_id: int
    date: date
    start_time: time


class CheckoutRequest(BaseModel):
    patient_id: int
    items: list[CartItem]


class FailedItem(BaseModel):
    service_id: int
    caregiver_id: int
    date: date
    start_time: time


class CheckoutSuccessResponse(BaseModel):
    status: str = "confirmed"
    booking_ids: list[int]


class CheckoutFailureResponse(BaseModel):
    status: str = "failed"
    failed_item: FailedItem
    reason: str
```

- [ ] **Step 2: Commit**

```bash
git add backend/schemas.py
git commit -m "feat: add Pydantic request/response schemas"
```

---

## Task 4: Seed Data Script

**Files:**
- Create: `backend/seed.py`

- [ ] **Step 1: Create seed script**

```python
import asyncio
from decimal import Decimal
from sqlalchemy import text
from database import engine, async_session, Base
from models import Service, Caregiver, Patient, CaregiverService


async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        # Clear existing data
        await session.execute(text("TRUNCATE services, caregivers, patients, caregiver_services, bookings RESTART IDENTITY CASCADE"))

        # Services
        services = [
            Service(name="Physiotherapy", duration_minutes=60, price=Decimal("1500.00")),
            Service(name="Wound Dressing", duration_minutes=30, price=Decimal("500.00")),
            Service(name="Blood Test", duration_minutes=15, price=Decimal("300.00")),
            Service(name="IV Therapy", duration_minutes=45, price=Decimal("800.00")),
        ]
        session.add_all(services)
        await session.flush()

        # Caregivers
        caregivers = [
            Caregiver(name="Dr. Priya Sharma"),
            Caregiver(name="Nurse Amit Kumar"),
            Caregiver(name="Dr. Sneha Patel"),
            Caregiver(name="Nurse Rahul Singh"),
        ]
        session.add_all(caregivers)
        await session.flush()

        # Patients
        patients = [
            Patient(name="Raj Malhotra", phone="9876543210"),
            Patient(name="Anita Desai", phone="9876543211"),
            Patient(name="Vikram Mehta", phone="9876543212"),
        ]
        session.add_all(patients)
        await session.flush()

        # Caregiver-Service mappings
        mappings = [
            # Dr. Priya: Physiotherapy, IV Therapy
            CaregiverService(caregiver_id=1, service_id=1),
            CaregiverService(caregiver_id=1, service_id=4),
            # Nurse Amit: Wound Dressing, Blood Test, IV Therapy
            CaregiverService(caregiver_id=2, service_id=2),
            CaregiverService(caregiver_id=2, service_id=3),
            CaregiverService(caregiver_id=2, service_id=4),
            # Dr. Sneha: Physiotherapy
            CaregiverService(caregiver_id=3, service_id=1),
            # Nurse Rahul: Wound Dressing, Blood Test
            CaregiverService(caregiver_id=4, service_id=2),
            CaregiverService(caregiver_id=4, service_id=3),
        ]
        session.add_all(mappings)

        await session.commit()
        print("Seed data inserted successfully!")


if __name__ == "__main__":
    asyncio.run(seed())
```

- [ ] **Step 2: Create database and run seed**

Run: `createdb famcare && cd backend && python seed.py`
Expected: "Seed data inserted successfully!"

- [ ] **Step 3: Commit**

```bash
git add backend/seed.py
git commit -m "feat: add seed data script"
```

---

## Task 5: Services Endpoint with Tests

**Files:**
- Create: `backend/routers/__init__.py`
- Create: `backend/routers/services.py`
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_services.py`
- Modify: `backend/main.py`

- [ ] **Step 1: Create routers/__init__.py**

```python
# Package marker
```

- [ ] **Step 2: Create tests/__init__.py**

```python
# Package marker
```

- [ ] **Step 3: Create tests/conftest.py with test fixtures**

```python
import asyncio
from decimal import Decimal
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from database import Base, get_db
from models import Service, Caregiver, Patient, CaregiverService
from main import app

TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/famcare_test"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
test_session = async_sessionmaker(test_engine, expire_on_commit=False)


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def db_session():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session() as session:
        # Clear all tables
        await session.execute(text("TRUNCATE services, caregivers, patients, caregiver_services, bookings RESTART IDENTITY CASCADE"))
        await session.commit()
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def seeded_db(db_session):
    """Database with standard test data."""
    services = [
        Service(name="Physiotherapy", duration_minutes=60, price=Decimal("1500.00")),
        Service(name="Wound Dressing", duration_minutes=30, price=Decimal("500.00")),
        Service(name="Blood Test", duration_minutes=15, price=Decimal("300.00")),
    ]
    db_session.add_all(services)
    await db_session.flush()

    caregivers = [
        Caregiver(name="Dr. Priya"),
        Caregiver(name="Nurse Amit"),
    ]
    db_session.add_all(caregivers)
    await db_session.flush()

    patients = [
        Patient(name="Patient A"),
        Patient(name="Patient B"),
    ]
    db_session.add_all(patients)
    await db_session.flush()

    # Dr. Priya does Physiotherapy, Nurse Amit does Wound Dressing and Blood Test
    mappings = [
        CaregiverService(caregiver_id=1, service_id=1),
        CaregiverService(caregiver_id=2, service_id=2),
        CaregiverService(caregiver_id=2, service_id=3),
    ]
    db_session.add_all(mappings)
    await db_session.commit()

    return db_session
```

- [ ] **Step 4: Write failing test for services endpoint**

Create `backend/tests/test_services.py`:

```python
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_get_services_returns_list(client: AsyncClient, seeded_db):
    response = await client.get("/services")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3
    assert data[0]["name"] == "Physiotherapy"
    assert data[0]["duration_minutes"] == 60
    assert data[0]["price"] == "1500.00"


@pytest.mark.asyncio
async def test_get_services_empty_when_no_data(client: AsyncClient, db_session):
    response = await client.get("/services")

    assert response.status_code == 200
    assert response.json() == []
```

- [ ] **Step 5: Run test to verify it fails**

Run: `cd backend && createdb famcare_test 2>/dev/null; pytest tests/test_services.py -v`
Expected: FAIL with 404 (endpoint not found)

- [ ] **Step 6: Create services router**

Create `backend/routers/services.py`:

```python
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Service
from schemas import ServiceResponse

router = APIRouter(prefix="/services", tags=["services"])


@router.get("", response_model=list[ServiceResponse])
async def get_services(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Service).order_by(Service.id))
    services = result.scalars().all()
    return services
```

- [ ] **Step 7: Register router in main.py**

Replace `backend/main.py`:

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import services

app = FastAPI(title="FamCare Booking API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(services.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
```

- [ ] **Step 8: Run test to verify it passes**

Run: `cd backend && pytest tests/test_services.py -v`
Expected: PASS

- [ ] **Step 9: Commit**

```bash
git add backend/routers/ backend/tests/ backend/main.py
git commit -m "feat: add GET /services endpoint with tests"
```

---

## Task 6: Caregivers Endpoint with Tests

**Files:**
- Create: `backend/routers/caregivers.py`
- Create: `backend/tests/test_caregivers.py`
- Modify: `backend/main.py`

- [ ] **Step 1: Write failing test**

Create `backend/tests/test_caregivers.py`:

```python
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_get_caregivers_for_service(client: AsyncClient, seeded_db):
    # Service 1 is Physiotherapy, done by Dr. Priya (id=1)
    response = await client.get("/caregivers", params={"service_id": 1})

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "Dr. Priya"


@pytest.mark.asyncio
async def test_get_caregivers_returns_multiple(client: AsyncClient, seeded_db):
    # Add another caregiver for service 1
    from models import CaregiverService
    seeded_db.add(CaregiverService(caregiver_id=2, service_id=1))
    await seeded_db.commit()

    response = await client.get("/caregivers", params={"service_id": 1})

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2


@pytest.mark.asyncio
async def test_get_caregivers_empty_for_unknown_service(client: AsyncClient, seeded_db):
    response = await client.get("/caregivers", params={"service_id": 999})

    assert response.status_code == 200
    assert response.json() == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_caregivers.py -v`
Expected: FAIL with 404

- [ ] **Step 3: Create caregivers router**

Create `backend/routers/caregivers.py`:

```python
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Caregiver, CaregiverService
from schemas import CaregiverResponse

router = APIRouter(prefix="/caregivers", tags=["caregivers"])


@router.get("", response_model=list[CaregiverResponse])
async def get_caregivers(
    service_id: int = Query(..., description="Filter by service ID"),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Caregiver)
        .join(CaregiverService)
        .where(CaregiverService.service_id == service_id)
        .order_by(Caregiver.id)
    )
    caregivers = result.scalars().all()
    return caregivers
```

- [ ] **Step 4: Register router in main.py**

Add to `backend/main.py` imports and include:

```python
from routers import services, caregivers

# ... after services router
app.include_router(caregivers.router)
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && pytest tests/test_caregivers.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/routers/caregivers.py backend/tests/test_caregivers.py backend/main.py
git commit -m "feat: add GET /caregivers endpoint with tests"
```

---

## Task 7: Slots Availability Endpoint with Tests

**Files:**
- Create: `backend/routers/slots.py`
- Create: `backend/tests/test_slots.py`
- Modify: `backend/main.py`

- [ ] **Step 1: Write failing tests**

Create `backend/tests/test_slots.py`:

```python
from datetime import date, time
import pytest
from httpx import AsyncClient
from models import Booking


@pytest.mark.asyncio
async def test_get_available_slots_all_free(client: AsyncClient, seeded_db):
    response = await client.get("/slots/available", params={
        "service_id": 1,
        "caregiver_id": 1,
        "date": "2025-06-01",
    })

    assert response.status_code == 200
    data = response.json()
    assert data["service_id"] == 1
    assert data["caregiver_id"] == 1
    # 08:00-20:00 = 12 hours = 48 fifteen-minute slots
    # But 60-min service needs to end by 20:00, so last start is 19:00
    # That's 08:00 to 19:00 = 11 hours = 44 slots
    assert len(data["slots"]) == 44


@pytest.mark.asyncio
async def test_slots_excludes_booked_time(client: AsyncClient, seeded_db):
    # Book 10:00-11:00 for caregiver 1
    seeded_db.add(Booking(
        service_id=1,
        caregiver_id=1,
        patient_id=1,
        date=date(2025, 6, 1),
        start_time=time(10, 0),
        end_time=time(11, 0),
    ))
    await seeded_db.commit()

    response = await client.get("/slots/available", params={
        "service_id": 1,
        "caregiver_id": 1,
        "date": "2025-06-01",
    })

    data = response.json()
    slot_times = [s["start_time"] for s in data["slots"]]

    # 60-min service: slots starting at 09:15, 09:30, 09:45, 10:00, 10:15, 10:30, 10:45 should be blocked
    # because they would overlap with 10:00-11:00
    assert "10:00:00" not in slot_times
    assert "10:15:00" not in slot_times
    assert "10:30:00" not in slot_times
    assert "10:45:00" not in slot_times
    # 09:00 is okay (09:00-10:00 doesn't overlap 10:00-11:00)
    assert "09:00:00" in slot_times
    # 11:00 is okay (11:00-12:00 doesn't overlap)
    assert "11:00:00" in slot_times


@pytest.mark.asyncio
async def test_slots_uses_service_duration(client: AsyncClient, seeded_db):
    # Blood Test is 15 minutes
    response = await client.get("/slots/available", params={
        "service_id": 3,
        "caregiver_id": 2,
        "date": "2025-06-01",
    })

    data = response.json()
    # 15-min service can start at 19:45 (ends 20:00)
    # 08:00 to 19:45 = 47 slots
    assert len(data["slots"]) == 47
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_slots.py -v`
Expected: FAIL with 404

- [ ] **Step 3: Create slots router**

Create `backend/routers/slots.py`:

```python
from datetime import date, time, datetime, timedelta
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Service, Booking
from schemas import AvailableSlotsResponse, SlotResponse

router = APIRouter(prefix="/slots", tags=["slots"])

OPERATING_START = time(8, 0)
OPERATING_END = time(20, 0)
SLOT_INCREMENT_MINUTES = 15


def generate_all_slots(service_duration: int) -> list[tuple[time, time]]:
    """Generate all possible slots for a service duration."""
    slots = []
    current = datetime.combine(date.today(), OPERATING_START)
    end_limit = datetime.combine(date.today(), OPERATING_END)

    while current + timedelta(minutes=service_duration) <= end_limit:
        slot_end = current + timedelta(minutes=service_duration)
        slots.append((current.time(), slot_end.time()))
        current += timedelta(minutes=SLOT_INCREMENT_MINUTES)

    return slots


def times_overlap(start1: time, end1: time, start2: time, end2: time) -> bool:
    """Check if two time ranges overlap."""
    return start1 < end2 and end1 > start2


@router.get("/available", response_model=AvailableSlotsResponse)
async def get_available_slots(
    service_id: int = Query(...),
    caregiver_id: int = Query(...),
    date_param: date = Query(..., alias="date"),
    db: AsyncSession = Depends(get_db),
):
    # Get service duration
    service = await db.get(Service, service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    # Get caregiver's bookings for this date
    result = await db.execute(
        select(Booking)
        .where(Booking.caregiver_id == caregiver_id)
        .where(Booking.date == date_param)
    )
    bookings = result.scalars().all()

    # Generate all possible slots and filter out conflicts
    all_slots = generate_all_slots(service.duration_minutes)
    available = []

    for slot_start, slot_end in all_slots:
        has_conflict = False
        for booking in bookings:
            if times_overlap(slot_start, slot_end, booking.start_time, booking.end_time):
                has_conflict = True
                break
        if not has_conflict:
            available.append(SlotResponse(start_time=slot_start, end_time=slot_end))

    return AvailableSlotsResponse(
        service_id=service_id,
        caregiver_id=caregiver_id,
        date=date_param,
        slots=available,
    )
```

- [ ] **Step 4: Register router in main.py**

Add to `backend/main.py`:

```python
from routers import services, caregivers, slots

app.include_router(slots.router)
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && pytest tests/test_slots.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/routers/slots.py backend/tests/test_slots.py backend/main.py
git commit -m "feat: add GET /slots/available endpoint with duration-aware filtering"
```

---

## Task 8: Booking Service (Core Logic)

**Files:**
- Create: `backend/services/__init__.py`
- Create: `backend/services/booking_service.py`

- [ ] **Step 1: Create services/__init__.py**

```python
# Package marker
```

- [ ] **Step 2: Create booking_service.py with atomic checkout logic**

```python
from datetime import datetime, timedelta, date, time
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Service, Booking
from schemas import CartItem, FailedItem


class ConflictError(Exception):
    def __init__(self, failed_item: FailedItem, reason: str):
        self.failed_item = failed_item
        self.reason = reason
        super().__init__(reason)


def time_to_datetime(t: time) -> datetime:
    """Convert time to datetime for arithmetic."""
    return datetime.combine(date.today(), t)


def datetime_to_time(dt: datetime) -> time:
    """Convert datetime back to time."""
    return dt.time()


def times_overlap(start1: time, end1: time, start2: time, end2: time) -> bool:
    """Check if two time ranges overlap. Adjacent slots (end1 == start2) do NOT overlap."""
    return start1 < end2 and end1 > start2


async def atomic_checkout(
    db: AsyncSession,
    patient_id: int,
    items: list[CartItem],
) -> list[int]:
    """
    Atomically book all items or rollback if any fails.
    Uses SELECT FOR UPDATE to lock caregiver bookings during validation.
    Returns list of booking IDs on success.
    Raises ConflictError on first conflict.
    """
    booking_ids = []

    for item in items:
        # Get service to compute end_time
        service = await db.get(Service, item.service_id)
        if not service:
            raise ConflictError(
                FailedItem(
                    service_id=item.service_id,
                    caregiver_id=item.caregiver_id,
                    date=item.date,
                    start_time=item.start_time,
                ),
                f"Service {item.service_id} not found",
            )

        new_start = item.start_time
        new_end = datetime_to_time(
            time_to_datetime(item.start_time) + timedelta(minutes=service.duration_minutes)
        )

        # Lock and check caregiver conflicts
        caregiver_bookings = await db.execute(
            select(Booking)
            .where(Booking.caregiver_id == item.caregiver_id)
            .where(Booking.date == item.date)
            .with_for_update()
        )

        for booking in caregiver_bookings.scalars():
            if times_overlap(new_start, new_end, booking.start_time, booking.end_time):
                raise ConflictError(
                    FailedItem(
                        service_id=item.service_id,
                        caregiver_id=item.caregiver_id,
                        date=item.date,
                        start_time=item.start_time,
                    ),
                    f"Caregiver is not available at {item.start_time.strftime('%H:%M')} on {item.date}",
                )

        # Check patient conflicts (same patient, same day, overlapping time)
        patient_bookings = await db.execute(
            select(Booking)
            .where(Booking.patient_id == patient_id)
            .where(Booking.date == item.date)
        )

        for booking in patient_bookings.scalars():
            if times_overlap(new_start, new_end, booking.start_time, booking.end_time):
                raise ConflictError(
                    FailedItem(
                        service_id=item.service_id,
                        caregiver_id=item.caregiver_id,
                        date=item.date,
                        start_time=item.start_time,
                    ),
                    f"You have another service at this time",
                )

        # Create booking
        booking = Booking(
            service_id=item.service_id,
            caregiver_id=item.caregiver_id,
            patient_id=patient_id,
            date=item.date,
            start_time=new_start,
            end_time=new_end,
        )
        db.add(booking)
        await db.flush()  # Get ID without committing
        booking_ids.append(booking.id)

    return booking_ids
```

- [ ] **Step 3: Commit**

```bash
git add backend/services/
git commit -m "feat: add booking service with atomic checkout logic"
```

---

## Task 9: Checkout Endpoint with Tests

**Files:**
- Create: `backend/routers/checkout.py`
- Create: `backend/tests/test_checkout.py`
- Modify: `backend/main.py`

- [ ] **Step 1: Write failing tests**

Create `backend/tests/test_checkout.py`:

```python
from datetime import date, time
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from models import Booking


@pytest.mark.asyncio
async def test_atomic_checkout_success(client: AsyncClient, seeded_db):
    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [
            {"service_id": 1, "caregiver_id": 1, "date": "2025-06-01", "start_time": "10:00:00"},
            {"service_id": 2, "caregiver_id": 2, "date": "2025-06-01", "start_time": "14:00:00"},
        ]
    })

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "confirmed"
    assert len(data["booking_ids"]) == 2


@pytest.mark.asyncio
async def test_atomic_checkout_rollback_on_conflict(client: AsyncClient, seeded_db):
    # Pre-book 14:00-14:30 for caregiver 2
    seeded_db.add(Booking(
        service_id=2,
        caregiver_id=2,
        patient_id=2,
        date=date(2025, 6, 1),
        start_time=time(14, 0),
        end_time=time(14, 30),
    ))
    await seeded_db.commit()

    # Try to book: first item is valid, second conflicts
    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [
            {"service_id": 1, "caregiver_id": 1, "date": "2025-06-01", "start_time": "10:00:00"},
            {"service_id": 2, "caregiver_id": 2, "date": "2025-06-01", "start_time": "14:00:00"},
        ]
    })

    assert response.status_code == 409
    data = response.json()
    assert data["status"] == "failed"
    assert data["failed_item"]["start_time"] == "14:00:00"

    # Verify NO bookings were created (rollback worked)
    result = await seeded_db.execute(
        select(Booking).where(Booking.patient_id == 1)
    )
    assert len(result.scalars().all()) == 0


@pytest.mark.asyncio
async def test_checkout_returns_booking_ids(client: AsyncClient, seeded_db):
    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [
            {"service_id": 1, "caregiver_id": 1, "date": "2025-06-01", "start_time": "10:00:00"},
        ]
    })

    assert response.status_code == 200
    data = response.json()
    assert len(data["booking_ids"]) == 1
    assert isinstance(data["booking_ids"][0], int)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_checkout.py -v`
Expected: FAIL with 404

- [ ] **Step 3: Create checkout router**

Create `backend/routers/checkout.py`:

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from schemas import CheckoutRequest, CheckoutSuccessResponse, CheckoutFailureResponse
from services.booking_service import atomic_checkout, ConflictError

router = APIRouter(prefix="/cart", tags=["checkout"])


@router.post("/checkout", response_model=CheckoutSuccessResponse, responses={409: {"model": CheckoutFailureResponse}})
async def checkout(
    request: CheckoutRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        async with db.begin():
            booking_ids = await atomic_checkout(db, request.patient_id, request.items)
            return CheckoutSuccessResponse(booking_ids=booking_ids)
    except ConflictError as e:
        raise HTTPException(
            status_code=409,
            detail={
                "status": "failed",
                "failed_item": {
                    "service_id": e.failed_item.service_id,
                    "caregiver_id": e.failed_item.caregiver_id,
                    "date": str(e.failed_item.date),
                    "start_time": str(e.failed_item.start_time),
                },
                "reason": e.reason,
            },
        )
```

- [ ] **Step 4: Register router in main.py**

Add to `backend/main.py`:

```python
from routers import services, caregivers, slots, checkout

app.include_router(checkout.router)
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && pytest tests/test_checkout.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/routers/checkout.py backend/tests/test_checkout.py backend/main.py
git commit -m "feat: add POST /cart/checkout with atomic transaction"
```

---

## Task 10: Conflict Detection Tests

**Files:**
- Create: `backend/tests/test_conflicts.py`

- [ ] **Step 1: Write conflict detection tests**

Create `backend/tests/test_conflicts.py`:

```python
from datetime import date, time
import pytest
from httpx import AsyncClient
from models import Booking


@pytest.mark.asyncio
async def test_caregiver_overlap_blocked(client: AsyncClient, seeded_db):
    """Same caregiver, overlapping time is rejected."""
    # Book 10:00-11:00
    seeded_db.add(Booking(
        service_id=1, caregiver_id=1, patient_id=2,
        date=date(2025, 6, 1),
        start_time=time(10, 0), end_time=time(11, 0),
    ))
    await seeded_db.commit()

    # Try to book 10:30 (overlaps with 10:00-11:00)
    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [{"service_id": 1, "caregiver_id": 1, "date": "2025-06-01", "start_time": "10:30:00"}]
    })

    assert response.status_code == 409
    assert "not available" in response.json()["detail"]["reason"]


@pytest.mark.asyncio
async def test_patient_overlap_blocked(client: AsyncClient, seeded_db):
    """Same patient, overlapping services on same day is rejected."""
    # Patient 1 has 10:00-11:00 booked
    seeded_db.add(Booking(
        service_id=1, caregiver_id=1, patient_id=1,
        date=date(2025, 6, 1),
        start_time=time(10, 0), end_time=time(11, 0),
    ))
    await seeded_db.commit()

    # Same patient tries to book 10:30 with different caregiver
    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [{"service_id": 2, "caregiver_id": 2, "date": "2025-06-01", "start_time": "10:30:00"}]
    })

    assert response.status_code == 409
    assert "another service" in response.json()["detail"]["reason"]


@pytest.mark.asyncio
async def test_duration_used_not_start_time(client: AsyncClient, seeded_db):
    """60-min slot at 10:00 blocks 10:00-11:00, not just 10:00."""
    # Book 10:00-11:00 (60 min)
    seeded_db.add(Booking(
        service_id=1, caregiver_id=1, patient_id=2,
        date=date(2025, 6, 1),
        start_time=time(10, 0), end_time=time(11, 0),
    ))
    await seeded_db.commit()

    # 10:45 start + 60 min = 11:45 end — overlaps with 10:00-11:00
    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [{"service_id": 1, "caregiver_id": 1, "date": "2025-06-01", "start_time": "10:45:00"}]
    })
    assert response.status_code == 409

    # 11:00 start + 60 min = 12:00 end — does NOT overlap (adjacent)
    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [{"service_id": 1, "caregiver_id": 1, "date": "2025-06-01", "start_time": "11:00:00"}]
    })
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_adjacent_slots_allowed(client: AsyncClient, seeded_db):
    """10:00-10:30 and 10:30-11:00 both succeed (no overlap)."""
    # Book first slot
    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [{"service_id": 2, "caregiver_id": 2, "date": "2025-06-01", "start_time": "10:00:00"}]
    })
    assert response.status_code == 200

    # Book adjacent slot with different patient
    response = await client.post("/cart/checkout", json={
        "patient_id": 2,
        "items": [{"service_id": 2, "caregiver_id": 2, "date": "2025-06-01", "start_time": "10:30:00"}]
    })
    assert response.status_code == 200
```

- [ ] **Step 2: Run tests**

Run: `cd backend && pytest tests/test_conflicts.py -v`
Expected: PASS

- [ ] **Step 3: Commit**

```bash
git add backend/tests/test_conflicts.py
git commit -m "test: add conflict detection tests for caregiver/patient overlaps"
```

---

## Task 11: Concurrent Checkout Test

**Files:**
- Create: `backend/tests/test_concurrent.py`

- [ ] **Step 1: Write concurrent checkout test**

Create `backend/tests/test_concurrent.py`:

```python
import asyncio
from datetime import date, time
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, func

from main import app
from database import get_db
from models import Booking


@pytest.mark.asyncio
async def test_concurrent_checkout_one_wins(seeded_db):
    """Two patients race for same caregiver+slot — exactly one wins."""

    async def override_get_db():
        yield seeded_db

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)

    results = []

    async def attempt_checkout(patient_id: int):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/cart/checkout", json={
                "patient_id": patient_id,
                "items": [{
                    "service_id": 1,
                    "caregiver_id": 1,
                    "date": "2025-06-01",
                    "start_time": "10:00:00",
                }]
            })
            results.append(response.status_code)

    # Run two checkouts concurrently
    await asyncio.gather(
        attempt_checkout(1),
        attempt_checkout(2),
    )

    app.dependency_overrides.clear()

    # Exactly one succeeds, one fails
    assert sorted(results) == [200, 409]

    # Only one booking exists
    count = await seeded_db.execute(
        select(func.count()).select_from(Booking).where(Booking.date == date(2025, 6, 1))
    )
    assert count.scalar() == 1
```

- [ ] **Step 2: Run test**

Run: `cd backend && pytest tests/test_concurrent.py -v`
Expected: PASS

- [ ] **Step 3: Commit**

```bash
git add backend/tests/test_concurrent.py
git commit -m "test: add concurrent checkout test proving SELECT FOR UPDATE works"
```

---

## Task 12: Run All Backend Tests

**Files:** None (verification only)

- [ ] **Step 1: Run full test suite**

Run: `cd backend && pytest tests/ -v --tb=short`
Expected: All tests PASS

- [ ] **Step 2: Commit any fixes if needed**

---

## Task 13: Flutter Project Setup

**Files:**
- Create: `flutter_app/` (via flutter create)
- Modify: `flutter_app/pubspec.yaml`
- Create: `flutter_app/lib/config.dart`

- [ ] **Step 1: Create Flutter project**

Run: `cd "C:/Users/Admin/Downloads/FamCare" && flutter create flutter_app --platforms=web,android,ios`

- [ ] **Step 2: Update pubspec.yaml dependencies**

Replace `flutter_app/pubspec.yaml`:

```yaml
name: famcare
description: FamCare Multi-Service Booking App

publish_to: 'none'

version: 1.0.0+1

environment:
  sdk: '>=3.0.0 <4.0.0'

dependencies:
  flutter:
    sdk: flutter
  flutter_riverpod: ^2.5.1
  riverpod_annotation: ^2.3.5
  http: ^1.2.1
  intl: ^0.19.0

dev_dependencies:
  flutter_test:
    sdk: flutter
  flutter_lints: ^3.0.0
  riverpod_generator: ^2.4.0
  build_runner: ^2.4.9

flutter:
  uses-material-design: true
```

- [ ] **Step 3: Create config.dart**

Create `flutter_app/lib/config.dart`:

```dart
class Config {
  static const String apiBaseUrl = 'http://localhost:8000';
}
```

- [ ] **Step 4: Install dependencies**

Run: `cd flutter_app && flutter pub get`

- [ ] **Step 5: Commit**

```bash
git add flutter_app/
git commit -m "feat: create Flutter project with Riverpod setup"
```

---

## Task 14: Flutter Models

**Files:**
- Create: `flutter_app/lib/models/service.dart`
- Create: `flutter_app/lib/models/caregiver.dart`
- Create: `flutter_app/lib/models/slot.dart`
- Create: `flutter_app/lib/models/cart_item.dart`
- Create: `flutter_app/lib/models/checkout_result.dart`

- [ ] **Step 1: Create service.dart**

```dart
class Service {
  final int id;
  final String name;
  final int durationMinutes;
  final double price;

  Service({
    required this.id,
    required this.name,
    required this.durationMinutes,
    required this.price,
  });

  factory Service.fromJson(Map<String, dynamic> json) {
    return Service(
      id: json['id'],
      name: json['name'],
      durationMinutes: json['duration_minutes'],
      price: double.parse(json['price'].toString()),
    );
  }
}
```

- [ ] **Step 2: Create caregiver.dart**

```dart
class Caregiver {
  final int id;
  final String name;

  Caregiver({required this.id, required this.name});

  factory Caregiver.fromJson(Map<String, dynamic> json) {
    return Caregiver(
      id: json['id'],
      name: json['name'],
    );
  }
}
```

- [ ] **Step 3: Create slot.dart**

```dart
class Slot {
  final String startTime;
  final String endTime;

  Slot({required this.startTime, required this.endTime});

  factory Slot.fromJson(Map<String, dynamic> json) {
    return Slot(
      startTime: json['start_time'],
      endTime: json['end_time'],
    );
  }

  String get displayTime {
    // Convert "10:00:00" to "10:00 AM"
    final parts = startTime.split(':');
    final hour = int.parse(parts[0]);
    final minute = parts[1];
    final period = hour >= 12 ? 'PM' : 'AM';
    final displayHour = hour > 12 ? hour - 12 : (hour == 0 ? 12 : hour);
    return '$displayHour:$minute $period';
  }
}
```

- [ ] **Step 4: Create cart_item.dart**

```dart
import 'service.dart';
import 'caregiver.dart';

class CartItem {
  final Service service;
  final Caregiver caregiver;
  final DateTime date;
  final String startTime;

  CartItem({
    required this.service,
    required this.caregiver,
    required this.date,
    required this.startTime,
  });

  Map<String, dynamic> toJson() {
    return {
      'service_id': service.id,
      'caregiver_id': caregiver.id,
      'date': '${date.year}-${date.month.toString().padLeft(2, '0')}-${date.day.toString().padLeft(2, '0')}',
      'start_time': startTime,
    };
  }

  String get displayTime {
    final parts = startTime.split(':');
    final hour = int.parse(parts[0]);
    final minute = parts[1];
    final period = hour >= 12 ? 'PM' : 'AM';
    final displayHour = hour > 12 ? hour - 12 : (hour == 0 ? 12 : hour);
    return '$displayHour:$minute $period';
  }
}
```

- [ ] **Step 5: Create checkout_result.dart**

```dart
class CheckoutResult {
  final bool success;
  final List<int>? bookingIds;
  final FailedItem? failedItem;
  final String? reason;

  CheckoutResult({
    required this.success,
    this.bookingIds,
    this.failedItem,
    this.reason,
  });

  factory CheckoutResult.fromSuccessJson(Map<String, dynamic> json) {
    return CheckoutResult(
      success: true,
      bookingIds: List<int>.from(json['booking_ids']),
    );
  }

  factory CheckoutResult.fromFailureJson(Map<String, dynamic> json) {
    final detail = json['detail'];
    return CheckoutResult(
      success: false,
      failedItem: FailedItem.fromJson(detail['failed_item']),
      reason: detail['reason'],
    );
  }
}

class FailedItem {
  final int serviceId;
  final int caregiverId;
  final String date;
  final String startTime;

  FailedItem({
    required this.serviceId,
    required this.caregiverId,
    required this.date,
    required this.startTime,
  });

  factory FailedItem.fromJson(Map<String, dynamic> json) {
    return FailedItem(
      serviceId: json['service_id'],
      caregiverId: json['caregiver_id'],
      date: json['date'],
      startTime: json['start_time'],
    );
  }
}
```

- [ ] **Step 6: Commit**

```bash
git add flutter_app/lib/models/
git commit -m "feat: add Flutter data models"
```

---

## Task 15: Flutter API Service

**Files:**
- Create: `flutter_app/lib/services/api_service.dart`

- [ ] **Step 1: Create api_service.dart**

```dart
import 'dart:convert';
import 'package:http/http.dart' as http;
import '../config.dart';
import '../models/service.dart';
import '../models/caregiver.dart';
import '../models/slot.dart';
import '../models/cart_item.dart';
import '../models/checkout_result.dart';

class ApiService {
  final String baseUrl = Config.apiBaseUrl;

  Future<List<Service>> getServices() async {
    final response = await http.get(Uri.parse('$baseUrl/services'));
    if (response.statusCode == 200) {
      final List<dynamic> data = json.decode(response.body);
      return data.map((json) => Service.fromJson(json)).toList();
    }
    throw Exception('Failed to load services');
  }

  Future<List<Caregiver>> getCaregivers(int serviceId) async {
    final response = await http.get(
      Uri.parse('$baseUrl/caregivers?service_id=$serviceId'),
    );
    if (response.statusCode == 200) {
      final List<dynamic> data = json.decode(response.body);
      return data.map((json) => Caregiver.fromJson(json)).toList();
    }
    throw Exception('Failed to load caregivers');
  }

  Future<List<Slot>> getAvailableSlots({
    required int serviceId,
    required int caregiverId,
    required DateTime date,
  }) async {
    final dateStr = '${date.year}-${date.month.toString().padLeft(2, '0')}-${date.day.toString().padLeft(2, '0')}';
    final response = await http.get(
      Uri.parse('$baseUrl/slots/available?service_id=$serviceId&caregiver_id=$caregiverId&date=$dateStr'),
    );
    if (response.statusCode == 200) {
      final data = json.decode(response.body);
      final List<dynamic> slots = data['slots'];
      return slots.map((json) => Slot.fromJson(json)).toList();
    }
    throw Exception('Failed to load slots');
  }

  Future<CheckoutResult> checkout({
    required int patientId,
    required List<CartItem> items,
  }) async {
    final response = await http.post(
      Uri.parse('$baseUrl/cart/checkout'),
      headers: {'Content-Type': 'application/json'},
      body: json.encode({
        'patient_id': patientId,
        'items': items.map((item) => item.toJson()).toList(),
      }),
    );

    if (response.statusCode == 200) {
      return CheckoutResult.fromSuccessJson(json.decode(response.body));
    } else if (response.statusCode == 409) {
      return CheckoutResult.fromFailureJson(json.decode(response.body));
    }
    throw Exception('Checkout failed: ${response.body}');
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add flutter_app/lib/services/
git commit -m "feat: add Flutter API service"
```

---

## Task 16: Flutter Providers

**Files:**
- Create: `flutter_app/lib/providers/services_provider.dart`
- Create: `flutter_app/lib/providers/caregivers_provider.dart`
- Create: `flutter_app/lib/providers/slots_provider.dart`
- Create: `flutter_app/lib/providers/cart_provider.dart`
- Create: `flutter_app/lib/providers/checkout_provider.dart`

- [ ] **Step 1: Create services_provider.dart**

```dart
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/service.dart';
import '../services/api_service.dart';

final apiServiceProvider = Provider((ref) => ApiService());

final servicesProvider = FutureProvider<List<Service>>((ref) async {
  final api = ref.read(apiServiceProvider);
  return api.getServices();
});
```

- [ ] **Step 2: Create caregivers_provider.dart**

```dart
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/caregiver.dart';
import 'services_provider.dart';

final caregiversProvider = FutureProvider.family<List<Caregiver>, int>((ref, serviceId) async {
  final api = ref.read(apiServiceProvider);
  return api.getCaregivers(serviceId);
});
```

- [ ] **Step 3: Create slots_provider.dart**

```dart
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/slot.dart';
import 'services_provider.dart';

class SlotParams {
  final int serviceId;
  final int caregiverId;
  final DateTime date;

  SlotParams({
    required this.serviceId,
    required this.caregiverId,
    required this.date,
  });

  @override
  bool operator ==(Object other) =>
      other is SlotParams &&
      other.serviceId == serviceId &&
      other.caregiverId == caregiverId &&
      other.date == date;

  @override
  int get hashCode => Object.hash(serviceId, caregiverId, date);
}

final slotsProvider = FutureProvider.family<List<Slot>, SlotParams>((ref, params) async {
  final api = ref.read(apiServiceProvider);
  return api.getAvailableSlots(
    serviceId: params.serviceId,
    caregiverId: params.caregiverId,
    date: params.date,
  );
});
```

- [ ] **Step 4: Create cart_provider.dart**

```dart
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/cart_item.dart';

class CartNotifier extends StateNotifier<List<CartItem>> {
  CartNotifier() : super([]);

  void addItem(CartItem item) {
    state = [...state, item];
  }

  void removeItem(int index) {
    state = [...state]..removeAt(index);
  }

  void clear() {
    state = [];
  }

  double get total {
    return state.fold(0, (sum, item) => sum + item.service.price);
  }
}

final cartProvider = StateNotifierProvider<CartNotifier, List<CartItem>>((ref) {
  return CartNotifier();
});

final cartTotalProvider = Provider<double>((ref) {
  final cart = ref.watch(cartProvider);
  return cart.fold(0, (sum, item) => sum + item.service.price);
});
```

- [ ] **Step 5: Create checkout_provider.dart**

```dart
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/checkout_result.dart';
import '../models/cart_item.dart';
import 'services_provider.dart';
import 'cart_provider.dart';

final checkoutProvider = FutureProvider.family<CheckoutResult, int>((ref, patientId) async {
  final api = ref.read(apiServiceProvider);
  final cart = ref.read(cartProvider);
  return api.checkout(patientId: patientId, items: cart);
});
```

- [ ] **Step 6: Commit**

```bash
git add flutter_app/lib/providers/
git commit -m "feat: add Riverpod providers"
```

---

## Task 17: Flutter Home Screen

**Files:**
- Create: `flutter_app/lib/screens/home_screen.dart`
- Create: `flutter_app/lib/widgets/service_card.dart`
- Modify: `flutter_app/lib/main.dart`

- [ ] **Step 1: Create service_card.dart**

```dart
import 'package:flutter/material.dart';
import '../models/service.dart';

class ServiceCard extends StatelessWidget {
  final Service service;
  final VoidCallback onTap;

  const ServiceCard({
    super.key,
    required this.service,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: ListTile(
        title: Text(service.name, style: const TextStyle(fontWeight: FontWeight.bold)),
        subtitle: Text('${service.durationMinutes} min'),
        trailing: Text(
          '₹${service.price.toStringAsFixed(0)}',
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
        onTap: onTap,
      ),
    );
  }
}
```

- [ ] **Step 2: Create home_screen.dart**

```dart
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../providers/services_provider.dart';
import '../providers/cart_provider.dart';
import '../widgets/service_card.dart';
import 'slot_picker_screen.dart';
import 'cart_screen.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final servicesAsync = ref.watch(servicesProvider);
    final cartCount = ref.watch(cartProvider).length;

    return Scaffold(
      appBar: AppBar(
        title: const Text('FamCare'),
        actions: [
          Stack(
            children: [
              IconButton(
                icon: const Icon(Icons.shopping_cart),
                onPressed: () {
                  Navigator.push(
                    context,
                    MaterialPageRoute(builder: (_) => const CartScreen()),
                  );
                },
              ),
              if (cartCount > 0)
                Positioned(
                  right: 8,
                  top: 8,
                  child: Container(
                    padding: const EdgeInsets.all(4),
                    decoration: const BoxDecoration(
                      color: Colors.red,
                      shape: BoxShape.circle,
                    ),
                    child: Text(
                      '$cartCount',
                      style: const TextStyle(color: Colors.white, fontSize: 12),
                    ),
                  ),
                ),
            ],
          ),
        ],
      ),
      body: servicesAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (err, _) => Center(child: Text('Error: $err')),
        data: (services) => ListView.builder(
          itemCount: services.length,
          itemBuilder: (context, index) {
            final service = services[index];
            return ServiceCard(
              service: service,
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (_) => SlotPickerScreen(service: service),
                  ),
                );
              },
            );
          },
        ),
      ),
    );
  }
}
```

- [ ] **Step 3: Update main.dart**

```dart
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'screens/home_screen.dart';

void main() {
  runApp(const ProviderScope(child: FamCareApp()));
}

class FamCareApp extends StatelessWidget {
  const FamCareApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'FamCare',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.teal),
        useMaterial3: true,
      ),
      home: const HomeScreen(),
      debugShowCheckedModeBanner: false,
    );
  }
}
```

- [ ] **Step 4: Commit**

```bash
git add flutter_app/lib/
git commit -m "feat: add home screen with service list"
```

---

## Task 18: Flutter Slot Picker Screen

**Files:**
- Create: `flutter_app/lib/screens/slot_picker_screen.dart`
- Create: `flutter_app/lib/widgets/slot_grid.dart`

- [ ] **Step 1: Create slot_grid.dart**

```dart
import 'package:flutter/material.dart';
import '../models/slot.dart';

class SlotGrid extends StatelessWidget {
  final List<Slot> slots;
  final String? selectedSlot;
  final Function(Slot) onSlotSelected;

  const SlotGrid({
    super.key,
    required this.slots,
    required this.selectedSlot,
    required this.onSlotSelected,
  });

  @override
  Widget build(BuildContext context) {
    return GridView.builder(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 4,
        childAspectRatio: 2,
        crossAxisSpacing: 8,
        mainAxisSpacing: 8,
      ),
      itemCount: slots.length,
      itemBuilder: (context, index) {
        final slot = slots[index];
        final isSelected = slot.startTime == selectedSlot;
        return GestureDetector(
          onTap: () => onSlotSelected(slot),
          child: Container(
            decoration: BoxDecoration(
              color: isSelected ? Colors.teal : Colors.grey[200],
              borderRadius: BorderRadius.circular(8),
            ),
            alignment: Alignment.center,
            child: Text(
              slot.displayTime,
              style: TextStyle(
                color: isSelected ? Colors.white : Colors.black87,
                fontWeight: isSelected ? FontWeight.bold : FontWeight.normal,
              ),
            ),
          ),
        );
      },
    );
  }
}
```

- [ ] **Step 2: Create slot_picker_screen.dart**

```dart
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import '../models/service.dart';
import '../models/caregiver.dart';
import '../models/slot.dart';
import '../models/cart_item.dart';
import '../providers/caregivers_provider.dart';
import '../providers/slots_provider.dart';
import '../providers/cart_provider.dart';
import '../widgets/slot_grid.dart';

class SlotPickerScreen extends ConsumerStatefulWidget {
  final Service service;

  const SlotPickerScreen({super.key, required this.service});

  @override
  ConsumerState<SlotPickerScreen> createState() => _SlotPickerScreenState();
}

class _SlotPickerScreenState extends ConsumerState<SlotPickerScreen> {
  DateTime selectedDate = DateTime.now().add(const Duration(days: 1));
  Caregiver? selectedCaregiver;
  String? selectedSlot;

  @override
  Widget build(BuildContext context) {
    final caregiversAsync = ref.watch(caregiversProvider(widget.service.id));

    return Scaffold(
      appBar: AppBar(title: Text(widget.service.name)),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Date picker
            const Text('Select Date', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            InkWell(
              onTap: () async {
                final picked = await showDatePicker(
                  context: context,
                  initialDate: selectedDate,
                  firstDate: DateTime.now(),
                  lastDate: DateTime.now().add(const Duration(days: 30)),
                );
                if (picked != null) {
                  setState(() {
                    selectedDate = picked;
                    selectedSlot = null;
                  });
                }
              },
              child: Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  border: Border.all(color: Colors.grey),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(DateFormat('EEE, MMM d, yyyy').format(selectedDate)),
                    const Icon(Icons.calendar_today),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 24),

            // Caregiver picker
            const Text('Select Caregiver', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            caregiversAsync.when(
              loading: () => const CircularProgressIndicator(),
              error: (err, _) => Text('Error: $err'),
              data: (caregivers) => DropdownButtonFormField<Caregiver>(
                value: selectedCaregiver,
                decoration: const InputDecoration(border: OutlineInputBorder()),
                hint: const Text('Choose a caregiver'),
                items: caregivers.map((c) => DropdownMenuItem(
                  value: c,
                  child: Text(c.name),
                )).toList(),
                onChanged: (caregiver) {
                  setState(() {
                    selectedCaregiver = caregiver;
                    selectedSlot = null;
                  });
                },
              ),
            ),
            const SizedBox(height: 24),

            // Time slots
            if (selectedCaregiver != null) ...[
              const Text('Select Time', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
              const SizedBox(height: 8),
              _buildSlots(),
            ],

            const SizedBox(height: 24),

            // Add to cart button
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: selectedSlot != null ? _addToCart : null,
                style: ElevatedButton.styleFrom(
                  padding: const EdgeInsets.all(16),
                  backgroundColor: Colors.teal,
                  foregroundColor: Colors.white,
                ),
                child: const Text('Add to Cart', style: TextStyle(fontSize: 18)),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildSlots() {
    final params = SlotParams(
      serviceId: widget.service.id,
      caregiverId: selectedCaregiver!.id,
      date: selectedDate,
    );
    final slotsAsync = ref.watch(slotsProvider(params));

    return slotsAsync.when(
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (err, _) => Text('Error: $err'),
      data: (slots) {
        if (slots.isEmpty) {
          return const Text('No slots available for this date');
        }
        return SlotGrid(
          slots: slots,
          selectedSlot: selectedSlot,
          onSlotSelected: (slot) {
            setState(() => selectedSlot = slot.startTime);
          },
        );
      },
    );
  }

  void _addToCart() {
    final cartItem = CartItem(
      service: widget.service,
      caregiver: selectedCaregiver!,
      date: selectedDate,
      startTime: selectedSlot!,
    );
    ref.read(cartProvider.notifier).addItem(cartItem);

    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Added to cart!')),
    );
    Navigator.pop(context);
  }
}
```

- [ ] **Step 3: Commit**

```bash
git add flutter_app/lib/screens/slot_picker_screen.dart flutter_app/lib/widgets/slot_grid.dart
git commit -m "feat: add slot picker screen"
```

---

## Task 19: Flutter Cart Screen

**Files:**
- Create: `flutter_app/lib/screens/cart_screen.dart`
- Create: `flutter_app/lib/widgets/cart_item_tile.dart`

- [ ] **Step 1: Create cart_item_tile.dart**

```dart
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../models/cart_item.dart';

class CartItemTile extends StatelessWidget {
  final CartItem item;
  final VoidCallback onRemove;

  const CartItemTile({
    super.key,
    required this.item,
    required this.onRemove,
  });

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    item.service.name,
                    style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    '${DateFormat('EEE, MMM d').format(item.date)} at ${item.displayTime}',
                    style: TextStyle(color: Colors.grey[600]),
                  ),
                  Text(
                    'with ${item.caregiver.name}',
                    style: TextStyle(color: Colors.grey[600]),
                  ),
                ],
              ),
            ),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  '₹${item.service.price.toStringAsFixed(0)}',
                  style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                ),
                IconButton(
                  icon: const Icon(Icons.delete_outline, color: Colors.red),
                  onPressed: onRemove,
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
```

- [ ] **Step 2: Create cart_screen.dart**

```dart
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../providers/cart_provider.dart';
import '../widgets/cart_item_tile.dart';
import 'result_screen.dart';

class CartScreen extends ConsumerWidget {
  const CartScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final cart = ref.watch(cartProvider);
    final total = ref.watch(cartTotalProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Your Cart')),
      body: cart.isEmpty
          ? const Center(
              child: Text('Your cart is empty', style: TextStyle(fontSize: 18)),
            )
          : Column(
              children: [
                Expanded(
                  child: ListView.builder(
                    itemCount: cart.length,
                    itemBuilder: (context, index) {
                      return CartItemTile(
                        item: cart[index],
                        onRemove: () {
                          ref.read(cartProvider.notifier).removeItem(index);
                        },
                      );
                    },
                  ),
                ),
                Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: Colors.grey[100],
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withOpacity(0.1),
                        blurRadius: 4,
                        offset: const Offset(0, -2),
                      ),
                    ],
                  ),
                  child: Column(
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          const Text('Total', style: TextStyle(fontSize: 20)),
                          Text(
                            '₹${total.toStringAsFixed(0)}',
                            style: const TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      SizedBox(
                        width: double.infinity,
                        child: ElevatedButton(
                          onPressed: () {
                            Navigator.pushReplacement(
                              context,
                              MaterialPageRoute(builder: (_) => const ResultScreen()),
                            );
                          },
                          style: ElevatedButton.styleFrom(
                            padding: const EdgeInsets.all(16),
                            backgroundColor: Colors.teal,
                            foregroundColor: Colors.white,
                          ),
                          child: const Text('Checkout', style: TextStyle(fontSize: 18)),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
    );
  }
}
```

- [ ] **Step 3: Commit**

```bash
git add flutter_app/lib/screens/cart_screen.dart flutter_app/lib/widgets/cart_item_tile.dart
git commit -m "feat: add cart screen"
```

---

## Task 20: Flutter Result Screen

**Files:**
- Create: `flutter_app/lib/screens/result_screen.dart`

- [ ] **Step 1: Create result_screen.dart**

```dart
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/checkout_result.dart';
import '../providers/services_provider.dart';
import '../providers/cart_provider.dart';
import 'home_screen.dart';
import 'cart_screen.dart';

final checkoutResultProvider = FutureProvider<CheckoutResult>((ref) async {
  final api = ref.read(apiServiceProvider);
  final cart = ref.read(cartProvider);
  // Using patient_id = 1 for demo
  return api.checkout(patientId: 1, items: cart);
});

class ResultScreen extends ConsumerWidget {
  const ResultScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final resultAsync = ref.watch(checkoutResultProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Booking Result'),
        automaticallyImplyLeading: false,
      ),
      body: resultAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (err, _) => _buildError(context, ref, err.toString()),
        data: (result) {
          if (result.success) {
            return _buildSuccess(context, ref, result);
          } else {
            return _buildFailure(context, ref, result);
          }
        },
      ),
    );
  }

  Widget _buildSuccess(BuildContext context, WidgetRef ref, CheckoutResult result) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.check_circle, color: Colors.green, size: 80),
            const SizedBox(height: 24),
            const Text(
              'Booking Confirmed!',
              style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 16),
            Text(
              '${result.bookingIds!.length} service(s) booked successfully',
              style: const TextStyle(fontSize: 16, color: Colors.grey),
            ),
            const SizedBox(height: 8),
            Text(
              'Booking IDs: ${result.bookingIds!.join(", ")}',
              style: const TextStyle(fontSize: 14, color: Colors.grey),
            ),
            const SizedBox(height: 32),
            ElevatedButton(
              onPressed: () {
                ref.read(cartProvider.notifier).clear();
                Navigator.pushAndRemoveUntil(
                  context,
                  MaterialPageRoute(builder: (_) => const HomeScreen()),
                  (route) => false,
                );
              },
              style: ElevatedButton.styleFrom(
                padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 16),
                backgroundColor: Colors.teal,
                foregroundColor: Colors.white,
              ),
              child: const Text('Book More Services'),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildFailure(BuildContext context, WidgetRef ref, CheckoutResult result) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.error, color: Colors.red, size: 80),
            const SizedBox(height: 24),
            const Text(
              'Booking Failed',
              style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.red[50],
                borderRadius: BorderRadius.circular(8),
              ),
              child: Column(
                children: [
                  Text(
                    'Service ID: ${result.failedItem!.serviceId}',
                    style: const TextStyle(fontSize: 16),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    '${result.failedItem!.date} at ${result.failedItem!.startTime}',
                    style: const TextStyle(fontSize: 16),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    result.reason!,
                    style: const TextStyle(fontSize: 14, fontStyle: FontStyle.italic),
                    textAlign: TextAlign.center,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 32),
            ElevatedButton(
              onPressed: () {
                ref.invalidate(checkoutResultProvider);
                Navigator.pushReplacement(
                  context,
                  MaterialPageRoute(builder: (_) => const CartScreen()),
                );
              },
              style: ElevatedButton.styleFrom(
                padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 16),
              ),
              child: const Text('Modify Cart'),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildError(BuildContext context, WidgetRef ref, String error) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.warning, color: Colors.orange, size: 80),
            const SizedBox(height: 24),
            const Text(
              'Something went wrong',
              style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 16),
            Text(error, textAlign: TextAlign.center),
            const SizedBox(height: 32),
            ElevatedButton(
              onPressed: () {
                ref.invalidate(checkoutResultProvider);
                Navigator.pushReplacement(
                  context,
                  MaterialPageRoute(builder: (_) => const CartScreen()),
                );
              },
              child: const Text('Go Back'),
            ),
          ],
        ),
      ),
    );
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add flutter_app/lib/screens/result_screen.dart
git commit -m "feat: add result screen with success/failure states"
```

---

## Task 21: README

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write README**

```markdown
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
  "status": "failed",
  "failed_item": {"service_id": 3, "date": "2025-06-02", "start_time": "15:00:00"},
  "reason": "Caregiver is not available at 15:00 on 2025-06-02"
}
```

## Tests

```bash
cd backend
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
| `test_concurrent_checkout` | Two threads race → exactly one wins |

## Tradeoffs & What Breaks Under Load

**What works well:**
- Atomic checkout is provably correct
- Overlap logic handles all interval cases
- Failure response gives UI exactly what it needs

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
- **Partial cart failure?** Full rollback always.
- **Price source?** Fixed per service in `services` table.
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: add README with design decisions and tradeoffs"
```

---

## Task 22: Final Verification

- [ ] **Step 1: Run all backend tests**

Run: `cd backend && pytest tests/ -v`
Expected: All PASS

- [ ] **Step 2: Start backend and seed data**

Run: `cd backend && python seed.py && uvicorn main:app --reload`

- [ ] **Step 3: Run Flutter app**

Run: `cd flutter_app && flutter run -d chrome`

- [ ] **Step 4: Manual test flow**

1. Select Physiotherapy → Pick date → Pick Dr. Priya → Pick 10:00 AM → Add to Cart
2. Select Wound Dressing → Pick same date → Pick Nurse Amit → Pick 2:00 PM → Add to Cart
3. Go to Cart → See 2 items with total
4. Checkout → See "Booking Confirmed!"
5. Try booking same slot again → See "Booking Failed" with reason

- [ ] **Step 5: Final commit**

```bash
git add .
git commit -m "chore: final verification complete"
```
