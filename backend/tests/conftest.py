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
