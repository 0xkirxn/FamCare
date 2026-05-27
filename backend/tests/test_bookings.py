from datetime import date, time, timedelta
import pytest
from httpx import AsyncClient
from models import Booking, BookingStatus


@pytest.mark.asyncio
async def test_get_booking_history(client: AsyncClient, seeded_db):
    """Get booking history for a patient."""
    # Create a booking first
    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [{
            "service_id": 1,
            "caregiver_id": 1,
            "date": "2025-06-01",
            "start_time": "10:00:00",
        }]
    })
    assert response.status_code == 200

    # Get booking history
    response = await client.get("/bookings/patient/1")
    assert response.status_code == 200

    data = response.json()
    assert data["patient_id"] == 1
    assert data["total_count"] == 1
    assert len(data["bookings"]) == 1
    assert data["bookings"][0]["service_name"] == "Physiotherapy"
    assert data["bookings"][0]["status"] == "confirmed"


@pytest.mark.asyncio
async def test_get_single_booking(client: AsyncClient, seeded_db):
    """Get a single booking by ID."""
    # Create a booking
    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [{
            "service_id": 1,
            "caregiver_id": 1,
            "date": "2025-06-01",
            "start_time": "10:00:00",
        }]
    })
    booking_id = response.json()["booking_ids"][0]

    # Get the booking
    response = await client.get(f"/bookings/{booking_id}")
    assert response.status_code == 200

    data = response.json()
    assert data["id"] == booking_id
    assert data["service_name"] == "Physiotherapy"
    assert data["caregiver_name"] == "Dr. Priya"


@pytest.mark.asyncio
async def test_cancel_booking(client: AsyncClient, seeded_db):
    """Cancel a booking and verify refund logic."""
    # Create a booking for tomorrow (to ensure it's in the future)
    tomorrow = (date.today() + timedelta(days=2)).isoformat()

    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [{
            "service_id": 1,
            "caregiver_id": 1,
            "date": tomorrow,
            "start_time": "10:00:00",
        }]
    })
    booking_id = response.json()["booking_ids"][0]

    # Cancel the booking (use request with body)
    response = await client.request(
        "DELETE",
        f"/bookings/{booking_id}",
        json={"reason": "Changed my mind"}
    )
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "cancelled"
    assert data["booking_id"] == booking_id
    assert "refund" in data["message"].lower()

    # Verify booking is cancelled
    response = await client.get(f"/bookings/{booking_id}")
    assert response.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_cancelled_booking_frees_slot(client: AsyncClient, seeded_db):
    """After cancellation, the slot should be available again."""
    tomorrow = (date.today() + timedelta(days=2)).isoformat()

    # Book a slot
    response = await client.post("/cart/checkout", json={
        "patient_id": 1,
        "items": [{
            "service_id": 1,
            "caregiver_id": 1,
            "date": tomorrow,
            "start_time": "10:00:00",
        }]
    })
    booking_id = response.json()["booking_ids"][0]

    # Try to book same slot with patient 2 - should fail
    response = await client.post("/cart/checkout", json={
        "patient_id": 2,
        "items": [{
            "service_id": 1,
            "caregiver_id": 1,
            "date": tomorrow,
            "start_time": "10:00:00",
        }]
    })
    assert response.status_code == 409

    # Cancel first booking
    await client.delete(f"/bookings/{booking_id}")

    # Now patient 2 can book the same slot
    response = await client.post("/cart/checkout", json={
        "patient_id": 2,
        "items": [{
            "service_id": 1,
            "caregiver_id": 1,
            "date": tomorrow,
            "start_time": "10:00:00",
        }]
    })
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_idempotency_key_prevents_double_booking(client: AsyncClient, seeded_db):
    """Same idempotency key returns cached response, not double booking."""
    # First checkout
    response1 = await client.post(
        "/cart/checkout",
        json={
            "patient_id": 1,
            "items": [{
                "service_id": 1,
                "caregiver_id": 1,
                "date": "2025-06-01",
                "start_time": "10:00:00",
            }]
        },
        headers={"X-Idempotency-Key": "test-key-123"}
    )
    assert response1.status_code == 200
    booking_ids_1 = response1.json()["booking_ids"]

    # Same request with same key - should return cached response
    response2 = await client.post(
        "/cart/checkout",
        json={
            "patient_id": 1,
            "items": [{
                "service_id": 1,
                "caregiver_id": 1,
                "date": "2025-06-01",
                "start_time": "10:00:00",
            }]
        },
        headers={"X-Idempotency-Key": "test-key-123"}
    )
    assert response2.status_code == 200
    booking_ids_2 = response2.json()["booking_ids"]

    # Should be same booking IDs (not new ones)
    assert booking_ids_1 == booking_ids_2

    # Verify only one booking exists
    history = await client.get("/bookings/patient/1")
    assert history.json()["total_count"] == 1
