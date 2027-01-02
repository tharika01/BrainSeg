"""Add the cases table."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    """Make the change."""
    op.create_table(
        "cases",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("is_blank", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'analyzing', 'done', 'failed', 'cancelled')", name="known_status"
        ),
    )
    op.create_index(
        "one_blank_case_per_owner",
        "cases",
        ["owner_id"],
        unique=True,
        postgresql_where=sa.text("is_blank"),
    )
    op.create_index("newest_cases_first", "cases", ["owner_id", "created_at", "id"])


def downgrade() -> None:
    """Undo it."""
    op.drop_table("cases")
