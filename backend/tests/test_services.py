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
