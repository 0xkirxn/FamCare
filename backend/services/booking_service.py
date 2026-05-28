from datetime import datetime, timedelta, date, time
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fastapi import HTTPException
from models import Service, Booking, BookingStatus, Caregiver, Patient, WalletTransaction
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


# Store pending notifications to send after commit
_pending_notifications: list[tuple[int, date, str, str]] = []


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
    global _pending_notifications
    booking_ids = []
    _pending_notifications = []
    
    total_price = 0
    # First pass: validate services and calculate total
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
        total_price += service.price

    # Get patient (lock for wallet update)
    patient_result = await db.execute(
        select(Patient).where(Patient.id == patient_id).with_for_update()
    )
    patient = patient_result.scalar_one_or_none()

    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    # Wallet payment is optional - if balance available, use it
    use_wallet = patient.wallet_balance >= total_price

    for item in items:
        service = await db.get(Service, item.service_id)



        # Lock the caregiver row to prevent concurrent bookings
        # This is crucial: SELECT FOR UPDATE on bookings doesn't work when no bookings exist yet
        caregiver_result = await db.execute(
            select(Caregiver).where(Caregiver.id == item.caregiver_id).with_for_update()
        )
        caregiver = caregiver_result.scalar_one_or_none()
        if not caregiver:
            raise ConflictError(
                FailedItem(
                    service_id=item.service_id,
                    caregiver_id=item.caregiver_id,
                    date=item.date,
                    start_time=item.start_time,
                ),
                f"Caregiver {item.caregiver_id} not found",
            )

        new_start = item.start_time
        new_end = datetime_to_time(
            time_to_datetime(item.start_time) + timedelta(minutes=service.duration_minutes)
        )

        # Check caregiver availability window
        if caregiver.available_from and caregiver.available_until:
            if new_start < caregiver.available_from or new_end > caregiver.available_until:
                raise ConflictError(
                    FailedItem(
                        service_id=item.service_id,
                        caregiver_id=item.caregiver_id,
                        date=item.date,
                        start_time=item.start_time,
                    ),
                    f"Caregiver is only available {caregiver.available_from.strftime('%H:%M')}-{caregiver.available_until.strftime('%H:%M')}",
                )

        # Lock and check caregiver conflicts (only confirmed bookings)
        caregiver_bookings = await db.execute(
            select(Booking)
            .where(Booking.caregiver_id == item.caregiver_id)
            .where(Booking.date == item.date)
            .where(Booking.status == BookingStatus.CONFIRMED)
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
            .where(Booking.status == BookingStatus.CONFIRMED)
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
            status=BookingStatus.CONFIRMED,
        )
        db.add(booking)
        await db.flush()
        booking_ids.append(booking.id)

        # Queue WebSocket notification
        _pending_notifications.append((
            item.caregiver_id,
            item.date,
            str(new_start),
            str(new_end),
        ))

    # Deduct from wallet if they have sufficient balance
    if use_wallet and total_price > 0:
        patient.wallet_balance -= total_price
        # Build description with service names
        service_names = []
        for item in items:
            service = await db.get(Service, item.service_id)
            service_names.append(f"{service.name} ({item.date.strftime('%b %d')})")
        description = f"Booking: {', '.join(service_names)}"
        db.add(WalletTransaction(
            patient_id=patient.id,
            amount=total_price,
            transaction_type="debit",
            description=description,
        ))
        await db.flush()

    return booking_ids


async def send_booking_notifications():
    """Send WebSocket notifications for booked slots. Call after commit."""
    global _pending_notifications
    try:
        from routers.websocket import notify_slot_booked
        for caregiver_id, booking_date, start_time, end_time in _pending_notifications:
            await notify_slot_booked(caregiver_id, booking_date, start_time, end_time)
    except ImportError:
        pass  # WebSocket not available
    finally:
        _pending_notifications = []
