from datetime import date, time
from decimal import Decimal
from pydantic import BaseModel


# Service schemas
class ServiceResponse(BaseModel):
    id: int
    name: str
    duration_minutes: int
    price: Decimal

    class Config:
        from_attributes = True


# Caregiver schemas
class CaregiverResponse(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True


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
    patient_id: int
    items: list[CartItem]


class FailedItem(BaseModel):
    service_id: int
    caregiver_id: int
    date: date
    start_time: time


class CheckoutSuccessResponse(BaseModel):
    status: str = "confirmed"
    booking_ids: list[int]


class CheckoutFailureResponse(BaseModel):
    status: str = "failed"
    failed_item: FailedItem
    reason: str
