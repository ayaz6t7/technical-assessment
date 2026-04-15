"""
Seed script to populate the database with sample data for testing.
Run with: python seed_data.py
"""

import asyncio
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.config import settings
from app.core.security import hash_password
from app.models.organization import Organization
from app.models.user import User
from app.models.transaction import Transaction

# Use admin engine to bypass RLS for seeding
engine = create_async_engine(settings.ADMIN_DATABASE_URL, echo=True)
session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


SAMPLE_TRANSACTIONS = [
    {"payee": "Amazon Web Services", "amount": Decimal("2499.99"), "description": "Monthly cloud hosting", "metadata": {"project_code": "P001", "department": "Engineering"}},
    {"payee": "United Airlines", "amount": Decimal("1250.00"), "description": "Business travel to NYC", "metadata": {"trip_id": "T-2024-001", "traveler": "John Doe"}},
    {"payee": "Uber Technologies", "amount": Decimal("45.50"), "description": "Airport ride", "metadata": {"trip_id": "T-2024-001"}},
    {"payee": "Starbucks", "amount": Decimal("12.75"), "description": "Team coffee meeting", "metadata": {"team": "Backend"}},
    {"payee": "Dell Technologies", "amount": Decimal("8500.00"), "description": "New developer workstations (5x)", "metadata": {"purchase_order": "PO-2024-042", "asset_tag": "IT-LAPTOP-100"}},
    {"payee": "GitHub", "amount": Decimal("399.00"), "description": "Annual GitHub Enterprise subscription", "metadata": {"license_count": "25"}},
    {"payee": "Marriott Hotels", "amount": Decimal("675.00"), "description": "Hotel stay - client meeting", "metadata": {"trip_id": "T-2024-002", "client": "Acme Corp"}},
    {"payee": "Comcast Business", "amount": Decimal("299.99"), "description": "Office internet - monthly", "metadata": {"account": "BIZ-001"}},
    {"payee": "Acme Consulting LLC", "amount": Decimal("15000.00"), "description": "Q1 consulting engagement", "metadata": {"contract": "C-2024-007", "tax_category": "Professional Services"}},
    {"payee": "Office Depot", "amount": Decimal("187.50"), "description": "Printer paper and supplies", "metadata": {"internal_memo": "Approved by facilities"}},
    {"payee": "Google Cloud", "amount": Decimal("1875.00"), "description": "GCP BigQuery usage", "metadata": {"project_code": "P002", "department": "Data Science"}},
    {"payee": "Zoom Video", "amount": Decimal("149.90"), "description": "Monthly Zoom Pro licenses", "metadata": {"license_count": "10"}},
]


async def seed():
    async with session_factory() as session:
        # Create two organizations for multi-tenancy testing
        org1 = Organization(name="TechCorp Inc.")
        org2 = Organization(name="DataFlow Labs")
        session.add_all([org1, org2])
        await session.flush()

        # Create users
        user1 = User(
            email="alice@techcorp.com",
            hashed_password=hash_password("password123"),
            org_id=org1.id,
            role="admin",
        )
        user2 = User(
            email="bob@techcorp.com",
            hashed_password=hash_password("password123"),
            org_id=org1.id,
            role="member",
        )
        user3 = User(
            email="carol@dataflow.com",
            hashed_password=hash_password("password123"),
            org_id=org2.id,
            role="admin",
        )
        session.add_all([user1, user2, user3])
        await session.flush()

        # Create transactions for org1
        now = datetime.now(timezone.utc)
        for i, txn_data in enumerate(SAMPLE_TRANSACTIONS):
            txn = Transaction(
                org_id=org1.id,
                date=now - timedelta(days=i * 3),
                amount=txn_data["amount"],
                payee=txn_data["payee"],
                description=txn_data["description"],
                metadata_=txn_data["metadata"],
                created_by=user1.id,
            )
            session.add(txn)

        # Create a few transactions for org2 (to test RLS isolation)
        for i in range(3):
            txn = Transaction(
                org_id=org2.id,
                date=now - timedelta(days=i * 5),
                amount=Decimal("1000.00") * (i + 1),
                payee=f"Vendor {i+1}",
                description=f"DataFlow transaction #{i+1}",
                metadata_={"internal": True},
                created_by=user3.id,
            )
            session.add(txn)

        await session.commit()
        print("\n✅ Seed data created successfully!")
        print(f"   Org 1: {org1.name} (ID: {org1.id})")
        print(f"     - alice@techcorp.com / password123 (admin)")
        print(f"     - bob@techcorp.com / password123 (member)")
        print(f"     - {len(SAMPLE_TRANSACTIONS)} transactions")
        print(f"   Org 2: {org2.name} (ID: {org2.id})")
        print(f"     - carol@dataflow.com / password123 (admin)")
        print(f"     - 3 transactions")


if __name__ == "__main__":
    asyncio.run(seed())
