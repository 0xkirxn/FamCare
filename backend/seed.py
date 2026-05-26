import asyncio
from decimal import Decimal
from sqlalchemy import text
from database import engine, async_session, Base
from models import Service, Caregiver, Patient, CaregiverService


async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        # Clear existing data
        await session.execute(text("TRUNCATE services, caregivers, patients, caregiver_services, bookings RESTART IDENTITY CASCADE"))

        # Services
        services = [
            Service(name="Physiotherapy", duration_minutes=60, price=Decimal("1500.00")),
            Service(name="Wound Dressing", duration_minutes=30, price=Decimal("500.00")),
            Service(name="Blood Test", duration_minutes=15, price=Decimal("300.00")),
            Service(name="IV Therapy", duration_minutes=45, price=Decimal("800.00")),
        ]
        session.add_all(services)
        await session.flush()

        # Caregivers
        caregivers = [
            Caregiver(name="Dr. Priya Sharma"),
            Caregiver(name="Nurse Amit Kumar"),
            Caregiver(name="Dr. Sneha Patel"),
            Caregiver(name="Nurse Rahul Singh"),
        ]
        session.add_all(caregivers)
        await session.flush()

        # Patients
        patients = [
            Patient(name="Raj Malhotra", phone="9876543210"),
            Patient(name="Anita Desai", phone="9876543211"),
            Patient(name="Vikram Mehta", phone="9876543212"),
        ]
        session.add_all(patients)
        await session.flush()

        # Caregiver-Service mappings
        mappings = [
            # Dr. Priya: Physiotherapy, IV Therapy
            CaregiverService(caregiver_id=1, service_id=1),
            CaregiverService(caregiver_id=1, service_id=4),
            # Nurse Amit: Wound Dressing, Blood Test, IV Therapy
            CaregiverService(caregiver_id=2, service_id=2),
            CaregiverService(caregiver_id=2, service_id=3),
            CaregiverService(caregiver_id=2, service_id=4),
            # Dr. Sneha: Physiotherapy
            CaregiverService(caregiver_id=3, service_id=1),
            # Nurse Rahul: Wound Dressing, Blood Test
            CaregiverService(caregiver_id=4, service_id=2),
            CaregiverService(caregiver_id=4, service_id=3),
        ]
        session.add_all(mappings)

        await session.commit()
        print("Seed data inserted successfully!")


if __name__ == "__main__":
    asyncio.run(seed())
