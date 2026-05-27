from datetime import date, time, datetime, timedelta
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Service, Booking, BookingStatus, Caregiver
from schemas import AvailableSlotsResponse, SlotResponse

router = APIRouter(prefix="/slots", tags=["slots"])

SLOT_INCREMENT_MINUTES = 15


def generate_all_slots(
    service_duration: int,
    operating_start: time,
    operating_end: time,
) -> list[tuple[time, time]]:
    """Generate all possible slots for a service duration within operating hours."""
    slots = []
    current = datetime.combine(date.today(), operating_start)
    end_limit = datetime.combine(date.today(), operating_end)

    while current + timedelta(minutes=service_duration) <= end_limit:
        slot_end = current + timedelta(minutes=service_duration)
        slots.append((current.time(), slot_end.time()))
        current += timedelta(minutes=SLOT_INCREMENT_MINUTES)

    return slots


def times_overlap(start1: time, end1: time, start2: time, end2: time) -> bool:
    """Check if two time ranges overlap."""
    return start1 < end2 and end1 > start2


@router.get("/available", response_model=AvailableSlotsResponse)
async def get_available_slots(
    service_id: int = Query(...),
    caregiver_id: int = Query(...),
    date_param: date = Query(..., alias="date"),
    db: AsyncSession = Depends(get_db),
):
    # Get service duration
    service = await db.get(Service, service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    # Get caregiver availability window
    caregiver = await db.get(Caregiver, caregiver_id)
    if not caregiver:
        raise HTTPException(status_code=404, detail="Caregiver not found")

    operating_start = caregiver.available_from or time(8, 0)
    operating_end = caregiver.available_until or time(20, 0)

    # Get caregiver's confirmed bookings for this date
    result = await db.execute(
        select(Booking)
        .where(Booking.caregiver_id == caregiver_id)
        .where(Booking.date == date_param)
        .where(Booking.status == BookingStatus.CONFIRMED)
    )
    bookings = result.scalars().all()

    # Generate all possible slots and filter out conflicts
    all_slots = generate_all_slots(service.duration_minutes, operating_start, operating_end)
    available = []

    for slot_start, slot_end in all_slots:
        has_conflict = False
        for booking in bookings:
            if times_overlap(slot_start, slot_end, booking.start_time, booking.end_time):
                has_conflict = True
                break
        if not has_conflict:
            available.append(SlotResponse(start_time=slot_start, end_time=slot_end))

    return AvailableSlotsResponse(
        service_id=service_id,
        caregiver_id=caregiver_id,
        date=date_param,
        slots=available,
    )
