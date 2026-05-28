from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Patient
from auth import (
    Token,
    LoginRequest,
    RegisterRequest,
    verify_password,
    get_password_hash,
    create_access_token,
    get_current_patient,
    ACCESS_TOKEN_EXPIRE_MINUTES,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=Token)
async def register(
    request: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """Register a new patient account."""
    # Check if phone already exists
    existing = await db.execute(
        select(Patient).where(Patient.phone == request.phone)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Phone number already registered",
        )

    # Create new patient
    patient = Patient(
        name=request.name,
        phone=request.phone,
        email=request.email,
        password_hash=get_password_hash(request.password),
    )
    db.add(patient)
    await db.commit()
    await db.refresh(patient)

    # Generate token
    access_token = create_access_token(
        data={"sub": str(patient.id)},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )

    return Token(
        access_token=access_token,
        patient_id=patient.id,
        patient_name=patient.name,
    )


@router.post("/login", response_model=Token)
async def login(
    request: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Login with phone and password."""
    # Find patient by phone
    result = await db.execute(
        select(Patient).where(Patient.phone == request.phone)
    )
    patient = result.scalar_one_or_none()

    if not patient or not patient.password_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid phone or password",
        )

    if not verify_password(request.password, patient.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid phone or password",
        )

    # Generate token
    access_token = create_access_token(
        data={"sub": str(patient.id)},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )

    return Token(
        access_token=access_token,
        patient_id=patient.id,
        patient_name=patient.name,
    )


@router.get("/me")
async def get_me(patient: Patient = Depends(get_current_patient)):
    """Get current authenticated patient info."""
    return {
        "id": patient.id,
        "name": patient.name,
        "phone": patient.phone,
        "email": patient.email,
    }
