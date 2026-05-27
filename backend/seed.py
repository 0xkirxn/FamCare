import asyncio
from datetime import time
from decimal import Decimal
from sqlalchemy import text
from database import engine, async_session, Base
from models import Service, Caregiver, Patient, CaregiverService


async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        # Clear existing data (include new tables)
        await session.execute(text("""
            TRUNCATE services, caregivers, patients, caregiver_services, bookings,
            idempotency_keys, audit_logs RESTART IDENTITY CASCADE
        """))

        # Services
        services = [
            Service(name="Physiotherapy", duration_minutes=60, price=Decimal("1500.00")),
            Service(name="Wound Dressing", duration_minutes=30, price=Decimal("500.00")),
            Service(name="Blood Test", duration_minutes=15, price=Decimal("300.00")),
            Service(name="IV Therapy", duration_minutes=45, price=Decimal("800.00")),
        ]
        session.add_all(services)
        await session.flush()

        # Caregivers with ratings and availability windows
        caregivers = [
            Caregiver(
                name="Dr. Priya Sharma",
                phone="9876543001",
                rating=Decimal("4.9"),
                available_from=time(9, 0),  # 9 AM
                available_until=time(18, 0),  # 6 PM
            ),
            Caregiver(
                name="Nurse Amit Kumar",
                phone="9876543002",
                rating=Decimal("4.7"),
                available_from=time(8, 0),  # 8 AM
                available_until=time(20, 0),  # 8 PM
            ),
            Caregiver(
                name="Dr. Sneha Patel",
                phone="9876543003",
                rating=Decimal("4.8"),
                available_from=time(10, 0),  # 10 AM
                available_until=time(19, 0),  # 7 PM
            ),
            Caregiver(
                name="Nurse Rahul Singh",
                phone="9876543004",
                rating=Decimal("4.6"),
                available_from=time(7, 0),  # 7 AM - early bird
                available_until=time(15, 0),  # 3 PM
            ),
        ]
        session.add_all(caregivers)
        await session.flush()

        # Patients with email and password (password: "password123" for all)
        from auth import get_password_hash
        password_hash = get_password_hash("password123")

        patients = [
            Patient(name="Raj Malhotra", phone="9876543210", email="raj@example.com", password_hash=password_hash),
            Patient(name="Anita Desai", phone="9876543211", email="anita@example.com", password_hash=password_hash),
            Patient(name="Vikram Mehta", phone="9876543212", email="vikram@example.com", password_hash=password_hash),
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
        print("\nCaregivers availability:")
        for c in caregivers:
            print(f"  - {c.name}: {c.available_from.strftime('%H:%M')}-{c.available_until.strftime('%H:%M')} (Rating: {c.rating})")


if __name__ == "__main__":
    asyncio.run(seed())
