"""
AI-powered transaction categorization using an LLM API.

This module calls an external AI model to categorize transactions that the
rule engine couldn't confidently classify. The output is always validated
by the validation wrapper before being accepted.

If no AI API key is configured, this gracefully falls back to returning
a low-confidence "Uncategorized" result.
"""

import json
import logging

import httpx

from app.config import settings
from app.schemas.ai_validation import CategoryResult
from app.schemas.transaction import TransactionCreate
from app.services.categorization.rule_engine import VALID_CATEGORIES

logger = logging.getLogger(__name__)

CATEGORIZATION_PROMPT = """You are a financial transaction categorizer. Given a transaction, classify it into exactly one of these categories:

{categories}

Transaction details:
- Date: {date}
- Amount: ${amount}
- Payee: {payee}
- Description: {description}

Respond with ONLY a JSON object (no markdown, no explanation) with these fields:
- "category": one of the valid categories listed above
- "confidence": a number between 0 and 1 indicating your confidence
- "reasoning": a brief explanation for your choice

Example response:
{{"category": "Travel", "confidence": 0.85, "reasoning": "Uber is a ride-sharing service commonly used for business travel"}}
"""


async def categorize_with_ai(transaction: TransactionCreate) -> CategoryResult:
    """Call the AI API to categorize a transaction.

    Returns a CategoryResult with the AI's suggestion. This result must be
    validated by the validation wrapper before use.
    """
    if not settings.AI_API_KEY:
        logger.warning("No AI_API_KEY configured — skipping AI categorization")
        return CategoryResult(
            category="Uncategorized",
            confidence=0.0,
            source="ai",
            reasoning="AI categorization unavailable (no API key)",
        )

    prompt = CATEGORIZATION_PROMPT.format(
        categories="\n".join(f"- {c}" for c in VALID_CATEGORIES),
        date=transaction.date.isoformat(),
        amount=transaction.amount,
        payee=transaction.payee,
        description=transaction.description,
    )

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": settings.AI_API_KEY,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": "claude-haiku-4-5-20251001",
                    "max_tokens": 256,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            response.raise_for_status()
            result = response.json()

            # Extract text content from Claude's response
            text_content = result["content"][0]["text"]

            # Parse the JSON response
            parsed = json.loads(text_content)

            return CategoryResult(
                category=parsed.get("category", "Uncategorized"),
                confidence=float(parsed.get("confidence", 0.5)),
                source="ai",
                reasoning=parsed.get("reasoning", ""),
            )

    except httpx.HTTPStatusError as e:
        logger.error(f"AI API HTTP error: {e.response.status_code}")
        return CategoryResult(
            category="Uncategorized",
            confidence=0.0,
            source="ai",
            reasoning=f"AI API error: {e.response.status_code}",
        )
    except (json.JSONDecodeError, KeyError, IndexError) as e:
        logger.error(f"Failed to parse AI response: {e}")
        return CategoryResult(
            category="Uncategorized",
            confidence=0.0,
            source="ai",
            reasoning=f"AI response parsing failed: {str(e)}",
        )
    except Exception as e:
        logger.error(f"AI categorization failed: {e}")
        return CategoryResult(
            category="Uncategorized",
            confidence=0.0,
            source="ai",
            reasoning=f"AI categorization error: {str(e)}",
        )
