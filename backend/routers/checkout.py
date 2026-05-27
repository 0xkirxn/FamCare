import json
import hashlib
from fastapi import APIRouter, Depends, HTTPException, Header, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import IdempotencyKey, AuditLog, Patient
from schemas import (
    CheckoutRequest,
    AuthenticatedCheckoutRequest,
    CheckoutSuccessResponse,
    CheckoutFailureResponse,
)
from services.booking_service import atomic_checkout, ConflictError
from auth import get_current_patient, get_optional_patient
from routers.websocket import notify_slot_booked

router = APIRouter(prefix="/cart", tags=["checkout"])


def generate_idempotency_key(patient_id: int, items: list) -> str:
    """Generate deterministic key from request content."""
    content = f"{patient_id}:{json.dumps([i.model_dump(mode='json') for i in items], sort_keys=True, default=str)}"
    return hashlib.sha256(content.encode()).hexdigest()[:32]


@router.post("/checkout", response_model=CheckoutSuccessResponse, responses={409: {"model": CheckoutFailureResponse}})
async def checkout(
    request: CheckoutRequest,
    req: Request,
    db: AsyncSession = Depends(get_db),
    current_patient: Patient | None = Depends(get_optional_patient),
    x_idempotency_key: str | None = Header(None, alias="X-Idempotency-Key"),
):
    """
    Checkout cart items. Supports both authenticated and non-authenticated requests.
    - Authenticated: patient_id from JWT token (request.patient_id ignored)
    - Non-authenticated: patient_id from request body (backwards compatible)
    """
    # Use authenticated patient if available, otherwise use request body
    patient_id = current_patient.id if current_patient else request.patient_id

    # Generate or use provided idempotency key
    idem_key = x_idempotency_key or generate_idempotency_key(patient_id, request.items)

    # Check if we've seen this key before
    existing = await db.execute(
        select(IdempotencyKey).where(IdempotencyKey.key == idem_key)
    )
    existing_record = existing.scalar_one_or_none()

    if existing_record:
        # Return cached response - prevents double-booking on retry
        cached = json.loads(existing_record.response)
        if cached.get("status") == "confirmed":
            return CheckoutSuccessResponse(**cached)
        else:
            raise HTTPException(status_code=409, detail=cached)

    try:
        # Use begin_nested for savepoint (works whether or not a transaction is active)
        async with db.begin_nested():
            booking_ids = await atomic_checkout(db, patient_id, request.items)

            # Store successful response for idempotency
            response_data = {
                "status": "confirmed",
                "booking_ids": booking_ids,
                "idempotency_key": idem_key,
            }

            db.add(IdempotencyKey(
                key=idem_key,
                patient_id=patient_id,
                response=json.dumps(response_data),
            ))

            # Audit log
            client_ip = req.client.host if req.client else None
            db.add(AuditLog(
                event_type="booking_created",
                patient_id=patient_id,
                details=json.dumps({
                    "booking_ids": booking_ids,
                    "items_count": len(request.items),
                    "authenticated": current_patient is not None,
                }),
                ip_address=client_ip,
            ))

        # Commit the transaction
        await db.commit()

        # Send WebSocket notifications for booked slots
        for item in request.items:
            try:
                await notify_slot_booked(
                    item.caregiver_id,
                    item.date,
                    str(item.start_time),
                    str(item.start_time),  # end_time calculated server-side
                )
            except Exception:
                pass  # Don't fail checkout if notification fails

        return CheckoutSuccessResponse(**response_data)

    except ConflictError as e:
        await db.rollback()

        error_detail = {
            "status": "failed",
            "failed_item": {
                "service_id": e.failed_item.service_id,
                "caregiver_id": e.failed_item.caregiver_id,
                "date": str(e.failed_item.date),
                "start_time": str(e.failed_item.start_time),
            },
            "reason": e.reason,
        }

        # Don't cache failures - the conflict might be resolved (e.g., cancellation)
        raise HTTPException(status_code=409, detail=error_detail)


@router.post("/checkout/authenticated", response_model=CheckoutSuccessResponse, responses={409: {"model": CheckoutFailureResponse}})
async def checkout_authenticated(
    request: AuthenticatedCheckoutRequest,
    req: Request,
    db: AsyncSession = Depends(get_db),
    current_patient: Patient = Depends(get_current_patient),
    x_idempotency_key: str | None = Header(None, alias="X-Idempotency-Key"),
):
    """
    Authenticated checkout - requires JWT token.
    Patient ID is extracted from the token, not the request body.
    """
    patient_id = current_patient.id

    # Generate or use provided idempotency key
    idem_key = x_idempotency_key or generate_idempotency_key(patient_id, request.items)

    # Check if we've seen this key before
    existing = await db.execute(
        select(IdempotencyKey).where(IdempotencyKey.key == idem_key)
    )
    existing_record = existing.scalar_one_or_none()

    if existing_record:
        cached = json.loads(existing_record.response)
        if cached.get("status") == "confirmed":
            return CheckoutSuccessResponse(**cached)
        else:
            raise HTTPException(status_code=409, detail=cached)

    try:
        async with db.begin_nested():
            booking_ids = await atomic_checkout(db, patient_id, request.items)

            response_data = {
                "status": "confirmed",
                "booking_ids": booking_ids,
                "idempotency_key": idem_key,
            }

            db.add(IdempotencyKey(
                key=idem_key,
                patient_id=patient_id,
                response=json.dumps(response_data),
            ))

            client_ip = req.client.host if req.client else None
            db.add(AuditLog(
                event_type="booking_created",
                patient_id=patient_id,
                details=json.dumps({
                    "booking_ids": booking_ids,
                    "items_count": len(request.items),
                    "authenticated": True,
                    "patient_name": current_patient.name,
                }),
                ip_address=client_ip,
            ))

        await db.commit()

        # Send WebSocket notifications
        for item in request.items:
            try:
                await notify_slot_booked(
                    item.caregiver_id,
                    item.date,
                    str(item.start_time),
                    str(item.start_time),
                )
            except Exception:
                pass

        return CheckoutSuccessResponse(**response_data)

    except ConflictError as e:
        await db.rollback()

        error_detail = {
            "status": "failed",
            "failed_item": {
                "service_id": e.failed_item.service_id,
                "caregiver_id": e.failed_item.caregiver_id,
                "date": str(e.failed_item.date),
                "start_time": str(e.failed_item.start_time),
            },
            "reason": e.reason,
        }

        raise HTTPException(status_code=409, detail=error_detail)
