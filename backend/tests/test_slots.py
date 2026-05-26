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
