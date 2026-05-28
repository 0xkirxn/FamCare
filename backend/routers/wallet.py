import json
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Patient, WalletTransaction, AuditLog
from schemas import (
    WalletBalanceResponse,
    WalletTransactionResponse,
    AddFundsRequest,
    WithdrawRequest,
    WalletSuccessResponse,
)
from auth import get_current_patient

router = APIRouter(prefix="/wallet", tags=["wallet"])


@router.get("/", response_model=WalletBalanceResponse)
async def get_wallet_balance(
    db: AsyncSession = Depends(get_db),
    current_patient: Patient = Depends(get_current_patient),
):
    """Get current wallet balance and recent transactions."""
    result = await db.execute(
        select(WalletTransaction)
        .where(WalletTransaction.patient_id == current_patient.id)
        .order_by(WalletTransaction.created_at.desc())
        .limit(20)
    )
    transactions = result.scalars().all()

    return WalletBalanceResponse(
        patient_id=current_patient.id,
        balance=current_patient.wallet_balance,
        recent_transactions=[
            WalletTransactionResponse(
                id=t.id,
                amount=t.amount,
                transaction_type=t.transaction_type,
                description=t.description,
                reference_id=t.reference_id,
                created_at=t.created_at,
            )
            for t in transactions
        ],
    )


@router.post("/add-funds", response_model=WalletSuccessResponse)
async def add_funds(
    request: AddFundsRequest,
    req: Request,
    db: AsyncSession = Depends(get_db),
    current_patient: Patient = Depends(get_current_patient),
):
    """Add funds to wallet."""
    if request.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")

    async with db.begin_nested():
        # Lock patient row
        result = await db.execute(
            select(Patient).where(Patient.id == current_patient.id).with_for_update()
        )
        patient = result.scalar_one()

        patient.wallet_balance += request.amount

        # Add transaction record
        db.add(WalletTransaction(
            patient_id=patient.id,
            amount=request.amount,
            transaction_type="credit",
            description="Added funds to wallet",
        ))

        # Audit log
        client_ip = req.client.host if req.client else None
        db.add(AuditLog(
            event_type="wallet_funded",
            patient_id=patient.id,
            details=json.dumps({"amount": str(request.amount)}),
            ip_address=client_ip,
        ))

    await db.commit()

    return WalletSuccessResponse(
        message=f"Successfully added ₹{request.amount} to wallet",
        new_balance=patient.wallet_balance,
    )


@router.post("/withdraw", response_model=WalletSuccessResponse)
async def withdraw_funds(
    request: WithdrawRequest,
    req: Request,
    db: AsyncSession = Depends(get_db),
    current_patient: Patient = Depends(get_current_patient),
):
    """Withdraw funds from wallet."""
    if request.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")

    async with db.begin_nested():
        # Lock patient row
        result = await db.execute(
            select(Patient).where(Patient.id == current_patient.id).with_for_update()
        )
        patient = result.scalar_one()

        if patient.wallet_balance < request.amount:
            raise HTTPException(status_code=400, detail="Insufficient wallet balance")

        patient.wallet_balance -= request.amount

        # Add transaction record
        db.add(WalletTransaction(
            patient_id=patient.id,
            amount=request.amount,
            transaction_type="debit",
            description="Withdrawn to bank/card",
        ))

        # Audit log
        client_ip = req.client.host if req.client else None
        db.add(AuditLog(
            event_type="wallet_withdrawal",
            patient_id=patient.id,
            details=json.dumps({"amount": str(request.amount)}),
            ip_address=client_ip,
        ))

    await db.commit()

    return WalletSuccessResponse(
        message=f"Successfully withdrew ₹{request.amount}",
        new_balance=patient.wallet_balance,
    )
