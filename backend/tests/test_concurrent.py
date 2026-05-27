import asyncio
from datetime import date, time
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from decimal import Decimal

from main import app
from database import get_db, Base
from models import Booking, Service, Caregiver, Patient, CaregiverService

TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/famcare_test"


@pytest.mark.asyncio
async def test_concurrent_checkout_one_wins():
    """Two patients race for same caregiver+slot — exactly one wins."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as session:
        await session.execute(text("""
            TRUNCATE services, caregivers, patients, caregiver_services, bookings,
            idempotency_keys, audit_logs RESTART IDENTITY CASCADE
        """))
        session.add_all([
            Service(name="Physiotherapy", duration_minutes=60, price=Decimal("1500.00")),
        ])
        await session.flush()
        session.add_all([
            Caregiver(name="Dr. Priya", available_from=time(8, 0), available_until=time(20, 0)),
        ])
        await session.flush()
        session.add_all([
            Patient(name="Patient A"),
            Patient(name="Patient B"),
        ])
        await session.flush()
        session.add_all([
            CaregiverService(caregiver_id=1, service_id=1),
        ])
        await session.commit()

    results = []

    async def attempt_checkout(patient_id: int):
        async def get_fresh_db():
            async with session_factory() as s:
                yield s

        app.dependency_overrides[get_db] = get_fresh_db
        transport = ASGITransport(app=app)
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

    await asyncio.gather(
        attempt_checkout(1),
        attempt_checkout(2),
    )

    app.dependency_overrides.clear()

    assert sorted(results) == [200, 409]

    async with session_factory() as session:
        count = await session.execute(
            select(func.count()).select_from(Booking).where(Booking.date == date(2025, 6, 1))
        )
        assert count.scalar() == 1

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()
