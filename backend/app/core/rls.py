"""
Row-Level Security (RLS) helpers.

Key design decisions:
1. We use SET LOCAL (transaction-scoped) not SET (session-scoped) so it works
   correctly with connection pooling.
2. SET LOCAL does not support parameterized queries in PostgreSQL, so we must
   use string interpolation. To prevent SQL injection, we validate the org_id
   as a strict UUID before interpolation.
3. FORCE ROW LEVEL SECURITY is used on all tenant tables so even the table owner
   is subject to policies. Without this, the table owner bypasses RLS silently.
"""

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def set_rls_context(session: AsyncSession, org_id: str) -> None:
    """Set the current tenant context for Row-Level Security.

    Must be called at the start of every transaction that accesses tenant data.
    Uses SET LOCAL so the setting is automatically reset when the transaction ends.

    Raises ValueError if org_id is not a valid UUID (defense-in-depth against injection).
    """
    # Validate UUID format before interpolation — defense-in-depth.
    # Even though org_id comes from a validated JWT, we never trust upstream alone.
    try:
        validated = uuid.UUID(org_id)
    except (ValueError, AttributeError) as e:
        raise ValueError(f"Invalid org_id for RLS context: {org_id}") from e

    # SET LOCAL does not support $1 parameterized queries in PostgreSQL,
    # so we interpolate the validated UUID string. This is safe because
    # uuid.UUID() guarantees the format is exactly [0-9a-f-]{36}.
    await session.execute(text(f"SET LOCAL app.current_org_id = '{validated}'"))
