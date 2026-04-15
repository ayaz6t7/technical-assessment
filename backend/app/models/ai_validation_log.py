import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AIValidationLog(Base):
    """Debugging table that logs AI categorization attempts and their validation results.

    This is the core of Requirement C — intercepting and logging AI hallucinations.
    """

    __tablename__ = "ai_validation_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("transactions.id"), nullable=False
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False
    )

    # What the AI suggested
    ai_suggested_category: Mapped[str] = mapped_column(String(100), nullable=False)
    ai_confidence: Mapped[float] = mapped_column(Numeric(3, 2), nullable=False)
    ai_raw_response: Mapped[str] = mapped_column(Text, nullable=False)

    # Validation outcome
    validation_result: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # accepted, rejected, corrected
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrected_category: Mapped[str | None] = mapped_column(String(100), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    transaction = relationship("Transaction", back_populates="ai_validation_logs")

    __table_args__ = (
        Index("idx_ai_validation_org", "org_id"),
        Index("idx_ai_validation_result", "validation_result"),
    )
