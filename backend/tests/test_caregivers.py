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
