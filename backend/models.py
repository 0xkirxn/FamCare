from datetime import date, time, datetime
from decimal import Decimal
from sqlalchemy import ForeignKey, String, Integer, Numeric, Date, Time, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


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

    services: Mapped[list["Service"]] = relationship(
        secondary="caregiver_services", back_populates="caregivers"
    )
    bookings: Mapped[list["Booking"]] = relationship(back_populates="caregiver")


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)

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
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    service: Mapped["Service"] = relationship()
    caregiver: Mapped["Caregiver"] = relationship(back_populates="bookings")
    patient: Mapped["Patient"] = relationship(back_populates="bookings")

    __table_args__ = (
        Index("idx_bookings_caregiver_date", "caregiver_id", "date"),
        Index("idx_bookings_patient_date", "patient_id", "date"),
    )
