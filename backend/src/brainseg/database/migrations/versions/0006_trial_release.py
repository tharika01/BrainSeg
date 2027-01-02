"""Allow release -1: the real outline model with a made-up tumor type."""

from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    """Make the change."""
    op.drop_constraint("release_is_not_negative", "release_in_use")
    op.create_check_constraint("known_kind_of_release", "release_in_use", "release >= -1")


def downgrade() -> None:
    """Undo it."""
    op.execute("DELETE FROM release_in_use WHERE release < 0")
    op.drop_constraint("known_kind_of_release", "release_in_use")
    op.create_check_constraint("release_is_not_negative", "release_in_use", "release >= 0")
