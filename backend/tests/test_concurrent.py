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
