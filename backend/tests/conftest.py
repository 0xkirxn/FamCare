from datetime import time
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


@pytest_asyncio.fixture
async def db_session():
    """Fresh database session for each test."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session = session_factory()
    try:
        await session.execute(text("""
            TRUNCATE services, caregivers, patients, caregiver_services, bookings,
            idempotency_keys, audit_logs RESTART IDENTITY CASCADE
        """))
        await session.commit()
        yield session
    finally:
        await session.close()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session):
    """HTTP client with injected test database."""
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
        Caregiver(
            name="Dr. Priya",
            rating=Decimal("4.9"),
            available_from=time(8, 0),
            available_until=time(20, 0),
        ),
        Caregiver(
            name="Nurse Amit",
            rating=Decimal("4.7"),
            available_from=time(8, 0),
            available_until=time(20, 0),
        ),
    ]
    db_session.add_all(caregivers)
    await db_session.flush()

    patients = [
        Patient(name="Patient A", email="a@test.com"),
        Patient(name="Patient B", email="b@test.com"),
    ]
    db_session.add_all(patients)
    await db_session.flush()

    mappings = [
        CaregiverService(caregiver_id=1, service_id=1),
        CaregiverService(caregiver_id=2, service_id=2),
        CaregiverService(caregiver_id=2, service_id=3),
    ]
    db_session.add_all(mappings)
    await db_session.commit()

    return db_session
