from datetime import date, time, datetime
from decimal import Decimal
from enum import Enum
from sqlalchemy import ForeignKey, String, Integer, Numeric, Date, Time, DateTime, Index, Text, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class BookingStatus(str, Enum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    duration_minutes: Mapped[int] = mapped_column(Integer)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    caregivers: Mapped[list["Caregiver"]] = relationship(
        secondary="caregiver_services", back_populates="services"
    )


class Caregiver(Base):
    __tablename__ = "caregivers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    rating: Mapped[Decimal | None] = mapped_column(Numeric(2, 1), nullable=True, default=5.0)

    # Availability windows (default 8am-8pm)
    available_from: Mapped[time] = mapped_column(Time, default=time(8, 0))
    available_until: Mapped[time] = mapped_column(Time, default=time(20, 0))

    services: Mapped[list["Service"]] = relationship(
        secondary="caregiver_services", back_populates="caregivers"
    )
    bookings: Mapped[list["Booking"]] = relationship(back_populates="caregiver")


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=True)
    email: Mapped[str | None] = mapped_column(String(100), nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    wallet_balance: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0.00)

    bookings: Mapped[list["Booking"]] = relationship(back_populates="patient")


class CaregiverService(Base):
    __tablename__ = "caregiver_services"

    caregiver_id: Mapped[int] = mapped_column(ForeignKey("caregivers.id"), primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), primary_key=True)


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    caregiver_id: Mapped[int] = mapped_column(ForeignKey("caregivers.id"))
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"))
    date: Mapped[date] = mapped_column(Date)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    status: Mapped[BookingStatus] = mapped_column(
        SQLEnum(BookingStatus), default=BookingStatus.CONFIRMED
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    service: Mapped["Service"] = relationship()
    caregiver: Mapped["Caregiver"] = relationship(back_populates="bookings")
    patient: Mapped["Patient"] = relationship(back_populates="bookings")

    __table_args__ = (
        Index("idx_bookings_caregiver_date", "caregiver_id", "date"),
        Index("idx_bookings_patient_date", "patient_id", "date"),
        Index("idx_bookings_status", "status"),
    )


class IdempotencyKey(Base):
    """Prevents duplicate checkout submissions."""
    __tablename__ = "idempotency_keys"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"))
    response: Mapped[str] = mapped_column(Text)  # JSON response
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_idempotency_created", "created_at"),
    )


class WalletTransaction(Base):
    """Tracks wallet credits and debits."""
    __tablename__ = "wallet_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    transaction_type: Mapped[str] = mapped_column(String(20))  # 'credit' or 'debit'
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True) # E.g., booking_id
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_wallet_transactions_patient", "patient_id"),
        Index("idx_wallet_transactions_created", "created_at"),
    )


class AuditLog(Base):
    """Tracks all booking-related events."""
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(50))  # booking_created, booking_cancelled, etc.
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id"), nullable=True)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patients.id"), nullable=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON details
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_audit_event_type", "event_type"),
        Index("idx_audit_created", "created_at"),
    )
