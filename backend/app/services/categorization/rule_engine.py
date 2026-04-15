"""
Rule-based transaction categorization engine.

Rules are evaluated in priority order (lowest number = highest priority).
The first matching rule wins. This provides deterministic, fast categorization
for common patterns before falling back to AI for ambiguous cases.

Design decision: Rules are defined as data structures, not hardcoded if/elif chains.
This makes them extensible (could be loaded from DB in the future) without code changes.
"""

import re
from dataclasses import dataclass
from decimal import Decimal

from app.schemas.ai_validation import CategoryResult
from app.schemas.transaction import TransactionCreate


# Valid categories — used for AI output validation too
VALID_CATEGORIES = [
    "Capital Expenditure",
    "Cloud Infrastructure",
    "Travel",
    "Meals & Entertainment",
    "Office Supplies",
    "Professional Services",
    "Payroll",
    "Utilities",
    "Marketing",
    "Software & Subscriptions",
    "Insurance",
    "Rent & Facilities",
    "Uncategorized",
]


@dataclass
class Rule:
    name: str
    priority: int
    category: str
    amount_min: Decimal | None = None
    amount_max: Decimal | None = None
    payee_pattern: str | None = None
    description_pattern: str | None = None

    def matches(self, transaction: TransactionCreate) -> bool:
        if self.amount_min is not None and transaction.amount < self.amount_min:
            return False
        if self.amount_max is not None and transaction.amount > self.amount_max:
            return False
        if self.payee_pattern and not re.search(
            self.payee_pattern, transaction.payee, re.IGNORECASE
        ):
            return False
        if self.description_pattern and not re.search(
            self.description_pattern, transaction.description, re.IGNORECASE
        ):
            return False
        return True


# Default rule set — ordered by priority
DEFAULT_RULES = [
    Rule(
        name="capital_expenditure",
        priority=1,
        category="Capital Expenditure",
        amount_min=Decimal("5000"),
    ),
    Rule(
        name="cloud_aws",
        priority=2,
        category="Cloud Infrastructure",
        payee_pattern=r"aws|amazon web services|azure|microsoft cloud|gcp|google cloud",
    ),
    Rule(
        name="travel",
        priority=3,
        category="Travel",
        payee_pattern=r"uber|lyft|airlines?|delta|united|southwest|marriott|hilton|airbnb|booking\.com",
    ),
    Rule(
        name="meals",
        priority=4,
        category="Meals & Entertainment",
        amount_max=Decimal("200"),
        description_pattern=r"lunch|dinner|coffee|restaurant|catering|meal",
    ),
    Rule(
        name="software",
        priority=5,
        category="Software & Subscriptions",
        payee_pattern=r"github|slack|jira|atlassian|zoom|notion|figma|adobe|microsoft 365|google workspace",
    ),
    Rule(
        name="office_supplies",
        priority=6,
        category="Office Supplies",
        payee_pattern=r"staples|office depot|amazon\.com",
        amount_max=Decimal("500"),
    ),
    Rule(
        name="payroll",
        priority=7,
        category="Payroll",
        description_pattern=r"salary|payroll|wages|bonus|commission",
    ),
    Rule(
        name="insurance",
        priority=8,
        category="Insurance",
        payee_pattern=r"insurance|allstate|geico|state farm|aetna|cigna",
    ),
    Rule(
        name="utilities",
        priority=9,
        category="Utilities",
        payee_pattern=r"electric|power|water|gas|internet|comcast|verizon|at&t",
    ),
]


def categorize_by_rules(transaction: TransactionCreate) -> CategoryResult:
    """Categorize a transaction using the rule engine.

    Returns a CategoryResult with high confidence if a rule matches,
    or 'Uncategorized' with low confidence as a fallback.
    """
    sorted_rules = sorted(DEFAULT_RULES, key=lambda r: r.priority)

    for rule in sorted_rules:
        if rule.matches(transaction):
            return CategoryResult(
                category=rule.category,
                confidence=0.95,
                source="rule_engine",
                reasoning=f"Matched rule: {rule.name}",
            )

    return CategoryResult(
        category="Uncategorized",
        confidence=0.1,
        source="rule_engine",
        reasoning="No rules matched",
    )
