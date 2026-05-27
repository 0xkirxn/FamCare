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
    assert data["detail"]["status"] == "failed"
    assert data["detail"]["failed_item"]["start_time"] == "14:00:00"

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
