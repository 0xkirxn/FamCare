from datetime import datetime, timedelta, date, time
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Service, Booking
from schemas import CartItem, FailedItem


class ConflictError(Exception):
    def __init__(self, failed_item: FailedItem, reason: str):
        self.failed_item = failed_item
        self.reason = reason
        super().__init__(reason)


def time_to_datetime(t: time) -> datetime:
    """Convert time to datetime for arithmetic."""
    return datetime.combine(date.today(), t)


def datetime_to_time(dt: datetime) -> time:
    """Convert datetime back to time."""
    return dt.time()


def times_overlap(start1: time, end1: time, start2: time, end2: time) -> bool:
    """Check if two time ranges overlap. Adjacent slots (end1 == start2) do NOT overlap."""
    return start1 < end2 and end1 > start2


async def atomic_checkout(
    db: AsyncSession,
    patient_id: int,
    items: list[CartItem],
) -> list[int]:
    """
    Atomically book all items or rollback if any fails.
    Uses SELECT FOR UPDATE to lock caregiver bookings during validation.
    Returns list of booking IDs on success.
    Raises ConflictError on first conflict.
    """
    booking_ids = []

    for item in items:
        service = await db.get(Service, item.service_id)
        if not service:
            raise ConflictError(
                FailedItem(
                    service_id=item.service_id,
                    caregiver_id=item.caregiver_id,
                    date=item.date,
                    start_time=item.start_time,
                ),
                f"Service {item.service_id} not found",
            )

        new_start = item.start_time
        new_end = datetime_to_time(
            time_to_datetime(item.start_time) + timedelta(minutes=service.duration_minutes)
        )

        # Lock and check caregiver conflicts
        caregiver_bookings = await db.execute(
            select(Booking)
            .where(Booking.caregiver_id == item.caregiver_id)
            .where(Booking.date == item.date)
            .with_for_update()
        )

        for booking in caregiver_bookings.scalars():
            if times_overlap(new_start, new_end, booking.start_time, booking.end_time):
                raise ConflictError(
                    FailedItem(
                        service_id=item.service_id,
                        caregiver_id=item.caregiver_id,
                        date=item.date,
                        start_time=item.start_time,
                    ),
                    f"Caregiver is not available at {item.start_time.strftime('%H:%M')} on {item.date}",
                )

        # Check patient conflicts (same patient, same day, overlapping time)
        patient_bookings = await db.execute(
            select(Booking)
            .where(Booking.patient_id == patient_id)
            .where(Booking.date == item.date)
        )

        for booking in patient_bookings.scalars():
            if times_overlap(new_start, new_end, booking.start_time, booking.end_time):
                raise ConflictError(
                    FailedItem(
                        service_id=item.service_id,
                        caregiver_id=item.caregiver_id,
                        date=item.date,
                        start_time=item.start_time,
                    ),
                    f"You have another service at this time",
                )

        # Create booking
        booking = Booking(
            service_id=item.service_id,
            caregiver_id=item.caregiver_id,
            patient_id=patient_id,
            date=item.date,
            start_time=new_start,
            end_time=new_end,
        )
        db.add(booking)
        await db.flush()
        booking_ids.append(booking.id)

    return booking_ids
