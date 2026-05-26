from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Caregiver, CaregiverService
from schemas import CaregiverResponse

router = APIRouter(prefix="/caregivers", tags=["caregivers"])


@router.get("", response_model=list[CaregiverResponse])
async def get_caregivers(
    service_id: int = Query(..., description="Filter by service ID"),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Caregiver)
        .join(CaregiverService)
        .where(CaregiverService.service_id == service_id)
        .order_by(Caregiver.id)
    )
    caregivers = result.scalars().all()
    return caregivers
