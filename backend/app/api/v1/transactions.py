import json
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.websocket import manager
from app.dependencies import get_current_user, get_db_with_rls
from app.models.user import User
from app.schemas.transaction import (
    MetadataUpdate,
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
    TransactionUpdate,
)
from app.services.categorization.validator import validated_categorize
from app.services.transaction_service import (
    create_transaction,
    delete_transaction,
    get_transaction,
    list_transactions,
    update_transaction_metadata,
    update_transaction_optimistic,
)

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("", response_model=TransactionListResponse)
async def list_transactions_endpoint(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    amount_min: float | None = None,
    amount_max: float | None = None,
    payee: str | None = None,
    category: str | None = None,
    metadata_filter: str | None = Query(
        None,
        description='JSON string for metadata containment query, e.g. {"project_code":"P001"}',
    ),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_with_rls),
):
    parsed_metadata = None
    if metadata_filter:
        try:
            parsed_metadata = json.loads(metadata_filter)
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid metadata_filter JSON",
            )

    transactions, total = await list_transactions(
        db,
        page=page,
        page_size=page_size,
        date_from=date_from,
        date_to=date_to,
        amount_min=amount_min,
        amount_max=amount_max,
        payee=payee,
        category=category,
        metadata_filter=parsed_metadata,
    )

    total_pages = (total + page_size - 1) // page_size

    return TransactionListResponse(
        items=[TransactionResponse.model_validate(t) for t in transactions],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction_endpoint(
    transaction_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_with_rls),
):
    txn = await get_transaction(db, transaction_id)
    if txn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found"
        )
    return TransactionResponse.model_validate(txn)


@router.post("", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
async def create_transaction_endpoint(
    data: TransactionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_with_rls),
):
    # Auto-categorize if no category provided
    if data.category is None:
        result = await validated_categorize(db, data, current_user.org_id)
        data.category = result.category

    txn = await create_transaction(db, data, current_user.org_id, current_user.id)

    await manager.broadcast_to_org(
        str(current_user.org_id),
        {
            "type": "transaction_created",
            "payload": TransactionResponse.model_validate(txn).model_dump(mode="json"),
            "user_id": str(current_user.id),
        },
    )

    return TransactionResponse.model_validate(txn)


@router.put("/{transaction_id}", response_model=TransactionResponse)
async def update_transaction_endpoint(
    transaction_id: uuid.UUID,
    data: TransactionUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_with_rls),
):
    """Update a transaction with optimistic locking.

    The client must provide the `version` they read. If another user modified
    the transaction in the meantime, this returns HTTP 409 with both versions
    so the client can resolve the conflict.
    """
    updated, current = await update_transaction_optimistic(
        db, transaction_id, data, current_user.id
    )

    if updated is None:
        # Conflict detected — version mismatch
        if current is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transaction not found",
            )

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Conflict: transaction was modified by another user",
                "server_version": TransactionResponse.model_validate(current).model_dump(
                    mode="json"
                ),
                "your_version": data.version,
            },
        )

    await manager.broadcast_to_org(
        str(current_user.org_id),
        {
            "type": "transaction_updated",
            "payload": TransactionResponse.model_validate(updated).model_dump(mode="json"),
            "user_id": str(current_user.id),
        },
    )

    return TransactionResponse.model_validate(updated)


@router.patch("/{transaction_id}/metadata", response_model=TransactionResponse)
async def update_metadata_endpoint(
    transaction_id: uuid.UUID,
    data: MetadataUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_with_rls),
):
    """Add or update dynamic metadata fields without affecting other fields."""
    txn = await update_transaction_metadata(db, transaction_id, data.fields, current_user.id)
    if txn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found"
        )
    return TransactionResponse.model_validate(txn)


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction_endpoint(
    transaction_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_with_rls),
):
    deleted = await delete_transaction(db, transaction_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found"
        )

    await manager.broadcast_to_org(
        str(current_user.org_id),
        {
            "type": "transaction_deleted",
            "payload": {"id": str(transaction_id)},
            "user_id": str(current_user.id),
        },
    )
