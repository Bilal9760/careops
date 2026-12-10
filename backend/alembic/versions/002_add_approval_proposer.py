"""Add proposed_by_user_id column to approvals for strict self-approval prevention.

Revision ID: 002_add_approval_proposer
Revises: 001_initial_schema_rls
Create Date: 2026-12-10 01:40:00+00:00
"""

from alembic import op
import sqlalchemy as sa

revision = "002_add_approval_proposer"
down_revision = "001_initial_schema_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "approvals",
        sa.Column(
            "proposed_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("profiles.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("approvals", "proposed_by_user_id")
