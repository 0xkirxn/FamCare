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
