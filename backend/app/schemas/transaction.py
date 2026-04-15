import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class TransactionCreate(BaseModel):
    date: datetime
    amount: Decimal = Field(max_digits=15, decimal_places=2)
    payee: str = Field(min_length=1, max_length=255)
    description: str = ""
    category: str | None = None
    metadata: dict = Field(default_factory=dict)


class TransactionUpdate(BaseModel):
    date: datetime | None = None
    amount: Decimal | None = Field(None, max_digits=15, decimal_places=2)
    payee: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    category: str | None = None
    metadata: dict | None = None
    version: int = Field(gt=0)  # Required — optimistic locking


class MetadataUpdate(BaseModel):
    """Partial update for dynamic metadata fields."""
    fields: dict = Field(
        ...,
        description="Key-value pairs to add or update in the transaction metadata"
    )


class TransactionResponse(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    date: datetime
    amount: Decimal
    payee: str
    description: str
    category: str | None
    metadata: dict = Field(default_factory=dict, validation_alias="metadata_")
    version: int
    created_by: uuid.UUID
    updated_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True, "populate_by_name": True}


class TransactionListResponse(BaseModel):
    items: list[TransactionResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ConflictResponse(BaseModel):
    """Returned when an optimistic lock conflict is detected (HTTP 409)."""
    detail: str = "Conflict: the transaction was modified by another user"
    server_version: TransactionResponse
    your_version: int
