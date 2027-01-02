"""Add the scans table."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    """Make the change."""
    op.create_table(
        "scans",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "case_id", sa.Uuid(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("scan_type", sa.Text(), nullable=False),
        sa.Column("fingerprint", sa.Text(), nullable=False),
        sa.Column("position", sa.ARRAY(sa.Float(53)), nullable=False),
        sa.Column("is_sample", sa.Boolean(), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "scan_type IN ('t1', 't1_contrast', 't2', 'flair')", name="known_scan_type"
        ),
        sa.UniqueConstraint("case_id", "scan_type", name="one_scan_per_slot"),
    )


def downgrade() -> None:
    """Undo it."""
    op.drop_table("scans")
