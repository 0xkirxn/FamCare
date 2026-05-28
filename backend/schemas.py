from datetime import date, time, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict
from typing import Literal


# Service schemas
class ServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    duration_minutes: int
    price: Decimal


# Caregiver schemas
class CaregiverResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    rating: Decimal | None = None
    available_from: time | None = None
    available_until: time | None = None


# Slot schemas
class SlotResponse(BaseModel):
    start_time: time
    end_time: time


class AvailableSlotsResponse(BaseModel):
    service_id: int
    caregiver_id: int
    date: date
    slots: list[SlotResponse]


# Checkout schemas
class CartItem(BaseModel):
    service_id: int
    caregiver_id: int
    date: date
    start_time: time


class CheckoutRequest(BaseModel):
    patient_id: int  # Used when not authenticated (backwards compatible)
    items: list[CartItem]


class AuthenticatedCheckoutRequest(BaseModel):
    items: list[CartItem]  # patient_id comes from JWT token


class FailedItem(BaseModel):
    service_id: int
    caregiver_id: int
    date: date
    start_time: time


class CheckoutSuccessResponse(BaseModel):
    status: str = "confirmed"
    booking_ids: list[int]
    idempotency_key: str | None = None


class CheckoutFailureResponse(BaseModel):
    status: str = "failed"
    failed_item: FailedItem
    reason: str


# Booking History schemas
class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    service_name: str
    caregiver_id: int
    caregiver_name: str
    date: date
    start_time: time
    end_time: time
    status: str
    price: Decimal
    created_at: datetime
    cancelled_at: datetime | None = None
    cancellation_reason: str | None = None


class BookingHistoryResponse(BaseModel):
    patient_id: int
    total_count: int
    bookings: list[BookingResponse]


# Cancellation schemas
class CancelBookingRequest(BaseModel):
    reason: str | None = None


class CancelBookingResponse(BaseModel):
    status: str = "cancelled"
    booking_id: int
    refund_amount: Decimal | None = None
    message: str


# Rate limit error
class RateLimitResponse(BaseModel):
    error: str = "rate_limit_exceeded"
    retry_after_seconds: int
    message: str


# Wallet schemas
class WalletTransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    amount: Decimal
    transaction_type: str
    description: str | None
    reference_id: int | None
    created_at: datetime


class WalletBalanceResponse(BaseModel):
    patient_id: int
    balance: Decimal
    recent_transactions: list[WalletTransactionResponse]


class AddFundsRequest(BaseModel):
    amount: Decimal


class WithdrawRequest(BaseModel):
    amount: Decimal


class WalletSuccessResponse(BaseModel):
    status: str = "success"
    message: str
    new_balance: Decimal

