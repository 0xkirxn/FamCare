import json
from datetime import datetime, date
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import get_db
from models import Booking, BookingStatus, AuditLog, Service, Patient, WalletTransaction
from schemas import (
    BookingResponse,
    BookingHistoryResponse,
    CancelBookingRequest,
    CancelBookingResponse,
)

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.get("/patient/{patient_id}", response_model=BookingHistoryResponse)
async def get_booking_history(
    patient_id: int,
    status: BookingStatus | None = Query(None, description="Filter by status"),
    upcoming_only: bool = Query(False, description="Only show future bookings"),
    limit: int = Query(50, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """Get booking history for a patient."""
    query = (
        select(Booking)
        .where(Booking.patient_id == patient_id)
        .options(selectinload(Booking.service), selectinload(Booking.caregiver))
        .order_by(Booking.date.desc(), Booking.start_time.desc())
    )

    if status:
        query = query.where(Booking.status == status)

    if upcoming_only:
        query = query.where(Booking.date >= date.today())
        query = query.where(Booking.status == BookingStatus.CONFIRMED)

    # Get total count
    count_query = select(func.count()).select_from(Booking).where(Booking.patient_id == patient_id)
    if status:
        count_query = count_query.where(Booking.status == status)
    total = (await db.execute(count_query)).scalar()

    # Get paginated results
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    bookings = result.scalars().all()

    return BookingHistoryResponse(
        patient_id=patient_id,
        total_count=total,
        bookings=[
            BookingResponse(
                id=b.id,
                service_id=b.service_id,
                service_name=b.service.name,
                caregiver_id=b.caregiver_id,
                caregiver_name=b.caregiver.name,
                date=b.date,
                start_time=b.start_time,
                end_time=b.end_time,
                status=b.status.value,
                price=b.service.price,
                created_at=b.created_at,
                cancelled_at=b.cancelled_at,
                cancellation_reason=b.cancellation_reason,
            )
            for b in bookings
        ],
    )


@router.get("/{booking_id}", response_model=BookingResponse)
async def get_booking(
    booking_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a single booking by ID."""
    result = await db.execute(
        select(Booking)
        .where(Booking.id == booking_id)
        .options(selectinload(Booking.service), selectinload(Booking.caregiver))
    )
    booking = result.scalar_one_or_none()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    return BookingResponse(
        id=booking.id,
        service_id=booking.service_id,
        service_name=booking.service.name,
        caregiver_id=booking.caregiver_id,
        caregiver_name=booking.caregiver.name,
        date=booking.date,
        start_time=booking.start_time,
        end_time=booking.end_time,
        status=booking.status.value,
        price=booking.service.price,
        created_at=booking.created_at,
        cancelled_at=booking.cancelled_at,
        cancellation_reason=booking.cancellation_reason,
    )


@router.delete("/{booking_id}", response_model=CancelBookingResponse)
async def cancel_booking(
    booking_id: int,
    request: Request,
    body: CancelBookingRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Cancel a booking. Refund policy: full refund if cancelled 24h+ before appointment."""
    result = await db.execute(
        select(Booking)
        .where(Booking.id == booking_id)
        .options(selectinload(Booking.service))
        .with_for_update()
    )
    booking = result.scalar_one_or_none()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    if booking.status == BookingStatus.CANCELLED:
        raise HTTPException(status_code=400, detail="Booking is already cancelled")

    if booking.status == BookingStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Cannot cancel a completed booking")

    # Check if booking is in the past
    booking_datetime = datetime.combine(booking.date, booking.start_time)
    if booking_datetime < datetime.now():
        raise HTTPException(status_code=400, detail="Cannot cancel past bookings")

    # Calculate refund (full refund if 24h+ before, 50% if less)
    hours_until = (booking_datetime - datetime.now()).total_seconds() / 3600
    if hours_until >= 24:
        refund_amount = booking.service.price
        refund_message = "Full refund processed"
    elif hours_until >= 2:
        refund_amount = booking.service.price / 2
        refund_message = "50% refund processed (cancelled less than 24 hours before appointment)"
    else:
        refund_amount = None
        refund_message = "No refund (cancelled less than 2 hours before appointment)"

    # Update booking
    booking.status = BookingStatus.CANCELLED
    booking.cancelled_at = datetime.utcnow()
    booking.cancellation_reason = body.reason if body else None

    # Refund to wallet
    if refund_amount:
        patient_result = await db.execute(
            select(Patient).where(Patient.id == booking.patient_id).with_for_update()
        )
        patient = patient_result.scalar_one()
        patient.wallet_balance += refund_amount
        
        db.add(WalletTransaction(
            patient_id=patient.id,
            amount=refund_amount,
            transaction_type="credit",
            description=f"Refund: {booking.service.name} on {booking.date.strftime('%b %d')} at {booking.start_time.strftime('%I:%M %p')}",
            reference_id=booking.id,
        ))

    # Audit log
    client_ip = request.client.host if request.client else None
    db.add(AuditLog(
        event_type="booking_cancelled",
        booking_id=booking_id,
        patient_id=booking.patient_id,
        details=json.dumps({
            "reason": body.reason if body else None,
            "refund_amount": str(refund_amount) if refund_amount else None,
            "hours_until_appointment": round(hours_until, 1),
        }),
        ip_address=client_ip,
    ))

    await db.commit()

    return CancelBookingResponse(
        booking_id=booking_id,
        refund_amount=refund_amount,
        message=refund_message,
    )


@router.patch("/{booking_id}/complete")
async def mark_booking_complete(
    booking_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Mark a booking as completed (for admin/caregiver use)."""
    result = await db.execute(
        select(Booking).where(Booking.id == booking_id).with_for_update()
    )
    booking = result.scalar_one_or_none()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    if booking.status != BookingStatus.CONFIRMED:
        raise HTTPException(status_code=400, detail=f"Cannot complete a {booking.status.value} booking")

    booking.status = BookingStatus.COMPLETED
    await db.commit()

    return {"status": "completed", "booking_id": booking_id}
