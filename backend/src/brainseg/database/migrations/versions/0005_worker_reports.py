"""Add when each kind of worker last said that it is alive."""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    """Make the change."""
    op.create_table(
        "worker_reports",
        sa.Column("queue", sa.Text(), nullable=False),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("queue IN ('outline', 'type')", name="known_reporting_queue"),
        sa.PrimaryKeyConstraint("queue"),
    )


def downgrade() -> None:
    """Undo it."""
    op.drop_table("worker_reports")
