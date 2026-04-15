"""Initial schema with RLS

Revision ID: 001_initial
Revises:
Create Date: 2026-04-15
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Organizations
    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # Users
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column(
            "org_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id"),
            nullable=False,
        ),
        sa.Column("role", sa.String(50), server_default="member"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_org_id", "users", ["org_id"])

    # Transactions
    op.create_table(
        "transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "org_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id"),
            nullable=False,
        ),
        sa.Column("date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("amount", sa.Numeric(15, 2), nullable=False),
        sa.Column("payee", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("metadata", postgresql.JSONB, server_default="{}", nullable=False),
        sa.Column("version", sa.Integer, server_default="1", nullable=False),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column(
            "updated_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
    )

    # Composite index for tenant-scoped date queries (critical for RLS perf)
    op.create_index(
        "idx_transactions_org_date", "transactions", ["org_id", sa.text("date DESC")]
    )

    # GIN index with jsonb_path_ops — 2-3x smaller than default jsonb_ops
    op.execute(
        "CREATE INDEX idx_transactions_metadata_gin ON transactions "
        "USING GIN (metadata jsonb_path_ops)"
    )

    # Amount index for range queries
    op.create_index("idx_transactions_org_amount", "transactions", ["org_id", "amount"])

    # AI Validation Logs (debugging table)
    op.create_table(
        "ai_validation_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "transaction_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("transactions.id"),
            nullable=False,
        ),
        sa.Column(
            "org_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id"),
            nullable=False,
        ),
        sa.Column("ai_suggested_category", sa.String(100), nullable=False),
        sa.Column("ai_confidence", sa.Numeric(3, 2), nullable=False),
        sa.Column("ai_raw_response", sa.Text, nullable=False),
        sa.Column("validation_result", sa.String(20), nullable=False),
        sa.Column("rejection_reason", sa.Text, nullable=True),
        sa.Column("corrected_category", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_ai_validation_org", "ai_validation_logs", ["org_id"])
    op.create_index("idx_ai_validation_result", "ai_validation_logs", ["validation_result"])

    # ========================================
    # Row-Level Security (Requirement D)
    # ========================================

    # Enable RLS on transactions
    op.execute("ALTER TABLE transactions ENABLE ROW LEVEL SECURITY")
    # FORCE ensures even the table owner is subject to RLS policies
    # (AI-Correction #1: Without this, table owners bypass RLS silently)
    op.execute("ALTER TABLE transactions FORCE ROW LEVEL SECURITY")

    # Tenant isolation policy for transactions
    op.execute("""
        CREATE POLICY tenant_isolation_transactions ON transactions
            USING (org_id = current_setting('app.current_org_id')::uuid)
            WITH CHECK (org_id = current_setting('app.current_org_id')::uuid)
    """)

    # Enable RLS on ai_validation_logs
    op.execute("ALTER TABLE ai_validation_logs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE ai_validation_logs FORCE ROW LEVEL SECURITY")

    op.execute("""
        CREATE POLICY tenant_isolation_ai_logs ON ai_validation_logs
            USING (org_id = current_setting('app.current_org_id')::uuid)
            WITH CHECK (org_id = current_setting('app.current_org_id')::uuid)
    """)

    # Grant permissions to the application role
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO ledger_app")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ledger_app")


def downgrade() -> None:
    # Drop policies
    op.execute("DROP POLICY IF EXISTS tenant_isolation_ai_logs ON ai_validation_logs")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_transactions ON transactions")

    # Disable RLS
    op.execute("ALTER TABLE ai_validation_logs DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE transactions DISABLE ROW LEVEL SECURITY")

    # Drop tables
    op.drop_table("ai_validation_logs")
    op.drop_table("transactions")
    op.drop_table("users")
    op.drop_table("organizations")
