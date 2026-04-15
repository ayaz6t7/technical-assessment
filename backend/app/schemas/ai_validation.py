import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class AIValidationLogResponse(BaseModel):
    id: uuid.UUID
    transaction_id: uuid.UUID
    ai_suggested_category: str
    ai_confidence: Decimal
    ai_raw_response: str
    validation_result: str
    rejection_reason: str | None
    corrected_category: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CategoryResult(BaseModel):
    category: str
    confidence: float
    source: str  # "rule_engine" or "ai"
    reasoning: str = ""
