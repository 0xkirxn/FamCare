from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from schemas import CheckoutRequest, CheckoutSuccessResponse, CheckoutFailureResponse
from services.booking_service import atomic_checkout, ConflictError

router = APIRouter(prefix="/cart", tags=["checkout"])


@router.post("/checkout", response_model=CheckoutSuccessResponse, responses={409: {"model": CheckoutFailureResponse}})
async def checkout(
    request: CheckoutRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        async with db.begin():
            booking_ids = await atomic_checkout(db, request.patient_id, request.items)
            return CheckoutSuccessResponse(booking_ids=booking_ids)
    except ConflictError as e:
        raise HTTPException(
            status_code=409,
            detail={
                "status": "failed",
                "failed_item": {
                    "service_id": e.failed_item.service_id,
                    "caregiver_id": e.failed_item.caregiver_id,
                    "date": str(e.failed_item.date),
                    "start_time": str(e.failed_item.start_time),
                },
                "reason": e.reason,
            },
        )
