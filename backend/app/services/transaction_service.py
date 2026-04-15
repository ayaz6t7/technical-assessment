import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.transaction import Transaction
from app.schemas.transaction import TransactionCreate, TransactionUpdate


async def create_transaction(
    db: AsyncSession,
    data: TransactionCreate,
    org_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Transaction:
    txn = Transaction(
        org_id=org_id,
        date=data.date,
        amount=data.amount,
        payee=data.payee,
        description=data.description,
        category=data.category,
        metadata_=data.metadata,
        created_by=user_id,
    )
    db.add(txn)
    await db.flush()  # Persist to DB and populate server defaults (id, created_at, etc.)
    await db.refresh(txn)  # Refresh while still in the same transaction (RLS context intact)
    await db.commit()
    return txn


async def get_transaction(
    db: AsyncSession, transaction_id: uuid.UUID
) -> Transaction | None:
    result = await db.execute(
        select(Transaction).where(Transaction.id == transaction_id)
    )
    return result.scalar_one_or_none()


async def list_transactions(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 20,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    amount_min: float | None = None,
    amount_max: float | None = None,
    payee: str | None = None,
    category: str | None = None,
    metadata_filter: dict | None = None,
) -> tuple[list[Transaction], int]:
    """List transactions with filtering and pagination.

    RLS automatically filters by org_id (set via SET LOCAL in the dependency).
    """
    query = select(Transaction)

    # Apply filters
    if date_from:
        query = query.where(Transaction.date >= date_from)
    if date_to:
        query = query.where(Transaction.date <= date_to)
    if amount_min is not None:
        query = query.where(Transaction.amount >= amount_min)
    if amount_max is not None:
        query = query.where(Transaction.amount <= amount_max)
    if payee:
        query = query.where(Transaction.payee.ilike(f"%{payee}%"))
    if category:
        query = query.where(Transaction.category == category)

    # JSONB containment query — uses the GIN index with jsonb_path_ops
    if metadata_filter:
        query = query.where(
            Transaction.metadata_.op("@>")(metadata_filter)
        )

    # Count total before pagination
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # Apply pagination and ordering
    query = query.order_by(Transaction.date.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    transactions = list(result.scalars().all())

    return transactions, total


async def update_transaction_optimistic(
    db: AsyncSession,
    transaction_id: uuid.UUID,
    data: TransactionUpdate,
    user_id: uuid.UUID,
) -> tuple[Transaction | None, Transaction | None]:
    """Update a transaction with optimistic locking.

    Returns (updated_txn, None) on success, or (None, current_server_txn) on conflict.
    Both operations happen in a single transaction so the RLS context (SET LOCAL) is intact.
    """
    # Build the update values
    update_values: dict = {"updated_by": user_id, "version": Transaction.version + 1}

    if data.date is not None:
        update_values["date"] = data.date
    if data.amount is not None:
        update_values["amount"] = data.amount
    if data.payee is not None:
        update_values["payee"] = data.payee
    if data.description is not None:
        update_values["description"] = data.description
    if data.category is not None:
        update_values["category"] = data.category
    if data.metadata is not None:
        update_values["metadata_"] = data.metadata

    # Optimistic lock: only update if version matches
    stmt = (
        update(Transaction)
        .where(Transaction.id == transaction_id, Transaction.version == data.version)
        .values(**update_values)
        .returning(Transaction)
    )

    result = await db.execute(stmt)
    updated = result.scalar_one_or_none()

    if updated is None:
        # Version mismatch — fetch current server version in the SAME transaction
        # so SET LOCAL is still active and RLS works.
        current = await get_transaction(db, transaction_id)
        return None, current

    await db.commit()
    return updated, None


async def update_transaction_metadata(
    db: AsyncSession,
    transaction_id: uuid.UUID,
    fields: dict,
    user_id: uuid.UUID,
) -> Transaction | None:
    """Merge new metadata fields into existing metadata without replacing it."""
    txn = await get_transaction(db, transaction_id)
    if txn is None:
        return None

    # Merge new fields into existing metadata
    current_metadata = dict(txn.metadata_) if txn.metadata_ else {}
    current_metadata.update(fields)

    txn.metadata_ = current_metadata
    txn.updated_by = user_id
    await db.flush()
    await db.refresh(txn)
    await db.commit()
    return txn


async def delete_transaction(
    db: AsyncSession, transaction_id: uuid.UUID
) -> bool:
    txn = await get_transaction(db, transaction_id)
    if txn is None:
        return False
    await db.delete(txn)
    await db.commit()
    return True
