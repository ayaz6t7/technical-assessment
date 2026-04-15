"""
AI Validation Wrapper — the core of Requirement C.

This module intercepts AI-generated categorizations and validates them against
business rules before accepting. It catches:
1. Hallucinated categories (not in the valid list)
2. Amount-category mismatches (e.g., "Petty Cash" for $50,000)
3. Low-confidence results
4. Disagreements between AI and rule engine when AI confidence is low

All AI attempts are logged to the ai_validation_logs table for debugging
and auditing — this is the "separate debugging table" required by the spec.
"""

import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_validation_log import AIValidationLog
from app.schemas.ai_validation import CategoryResult
from app.schemas.transaction import TransactionCreate
from app.services.categorization.ai_categorizer import categorize_with_ai
from app.services.categorization.rule_engine import (
    VALID_CATEGORIES,
    categorize_by_rules,
)

logger = logging.getLogger(__name__)

# Confidence threshold — below this, reject AI output
AI_CONFIDENCE_THRESHOLD = 0.6

# Amount thresholds for sanity checks
AMOUNT_CATEGORY_RULES = {
    "Meals & Entertainment": {"max_amount": 500},
    "Office Supplies": {"max_amount": 2000},
    "Petty Cash": {"max_amount": 100},
}


def _validate_category_exists(category: str) -> str | None:
    """Check if the AI's suggested category is in our valid list."""
    if category not in VALID_CATEGORIES:
        return f"Hallucinated category: '{category}' is not in the valid category list"
    return None


def _validate_amount_sanity(category: str, amount: float) -> str | None:
    """Check if the category makes sense given the transaction amount."""
    rules = AMOUNT_CATEGORY_RULES.get(category)
    if rules:
        max_amount = rules.get("max_amount")
        if max_amount and float(amount) > max_amount:
            return (
                f"Amount sanity check failed: ${amount} is too high for "
                f"category '{category}' (max ${max_amount})"
            )
    return None


def _validate_confidence(confidence: float) -> str | None:
    """Reject low-confidence AI outputs."""
    if confidence < AI_CONFIDENCE_THRESHOLD:
        return f"Confidence too low: {confidence:.2f} (threshold: {AI_CONFIDENCE_THRESHOLD})"
    return None


def _validate_cross_check(
    ai_result: CategoryResult, rule_result: CategoryResult
) -> str | None:
    """If rule engine and AI disagree and AI confidence is below 0.8, prefer rules."""
    if (
        rule_result.category != "Uncategorized"
        and ai_result.category != rule_result.category
        and ai_result.confidence < 0.8
    ):
        return (
            f"Cross-validation failed: AI says '{ai_result.category}' "
            f"(confidence {ai_result.confidence:.2f}) but rule engine says "
            f"'{rule_result.category}' — preferring rule engine"
        )
    return None


async def _log_validation(
    db: AsyncSession,
    transaction: TransactionCreate,
    org_id: uuid.UUID,
    ai_result: CategoryResult,
    validation_result: str,
    rejection_reason: str | None,
    corrected_category: str | None,
    transaction_id: uuid.UUID | None = None,
) -> None:
    """Log the AI validation attempt to the debugging table."""
    log_entry = AIValidationLog(
        transaction_id=transaction_id or uuid.uuid4(),
        org_id=org_id,
        ai_suggested_category=ai_result.category,
        ai_confidence=ai_result.confidence,
        ai_raw_response=ai_result.reasoning,
        validation_result=validation_result,
        rejection_reason=rejection_reason,
        corrected_category=corrected_category,
    )
    db.add(log_entry)
    # Don't commit here — let the caller handle the transaction


async def validated_categorize(
    db: AsyncSession,
    transaction: TransactionCreate,
    org_id: uuid.UUID,
) -> CategoryResult:
    """Categorize a transaction with validation wrapper around AI output.

    Flow:
    1. Rule engine first (deterministic, fast)
    2. If rule engine is confident → use it, skip AI
    3. If ambiguous → ask AI, then validate AI output
    4. If AI fails validation → fall back to rule engine result
    5. Always log AI attempts to the debugging table
    """
    # Step 1: Try rule engine
    rule_result = categorize_by_rules(transaction)

    # Step 2: If rule engine is confident, use it directly
    if rule_result.confidence >= 0.9:
        return rule_result

    # Step 3: AI categorization for ambiguous cases
    ai_result = await categorize_with_ai(transaction)

    # Step 4: Validation wrapper — catch hallucinations and errors
    rejection_reasons = []

    reason = _validate_category_exists(ai_result.category)
    if reason:
        rejection_reasons.append(reason)

    reason = _validate_confidence(ai_result.confidence)
    if reason:
        rejection_reasons.append(reason)

    reason = _validate_amount_sanity(ai_result.category, float(transaction.amount))
    if reason:
        rejection_reasons.append(reason)

    reason = _validate_cross_check(ai_result, rule_result)
    if reason:
        rejection_reasons.append(reason)

    # Step 5: Determine final result and log
    if rejection_reasons:
        combined_reason = "; ".join(rejection_reasons)
        logger.warning(
            f"AI categorization rejected: {combined_reason}. "
            f"Falling back to rule engine: {rule_result.category}"
        )
        await _log_validation(
            db=db,
            transaction=transaction,
            org_id=org_id,
            ai_result=ai_result,
            validation_result="rejected",
            rejection_reason=combined_reason,
            corrected_category=rule_result.category,
        )
        return rule_result
    else:
        # AI passed validation
        await _log_validation(
            db=db,
            transaction=transaction,
            org_id=org_id,
            ai_result=ai_result,
            validation_result="accepted",
            rejection_reason=None,
            corrected_category=None,
        )
        return ai_result
