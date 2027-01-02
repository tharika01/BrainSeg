"""Add why a result is uncertain, and the size limit that applied."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    """Make the change."""
    op.add_column("analyses", sa.Column("uncertain_because", sa.Text()))
    op.add_column("analyses", sa.Column("size_limit_ml", sa.Float(53)))
    op.create_check_constraint(
        "known_uncertain_reason",
        "analyses",
        "uncertain_because IN ('models_disagree', 'not_sure_enough', 'too_small')",
    )


def downgrade() -> None:
    """Undo it."""
    op.drop_constraint("known_uncertain_reason", "analyses")
    op.drop_column("analyses", "size_limit_ml")
    op.drop_column("analyses", "uncertain_because")
