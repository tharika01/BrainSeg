"""Add the analyses, their steps, scans and jobs, and the release in use."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    """Make the change."""
    _add_analyses()
    _add_steps()
    _add_scans()
    _add_jobs()
    op.create_table(
        "release_in_use",
        sa.Column("is_only_row", sa.Boolean(), primary_key=True),
        sa.Column("release", sa.Integer(), nullable=False),
        sa.Column("chosen_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("is_only_row", name="one_release_in_use"),
        sa.CheckConstraint("release >= 0", name="release_is_not_negative"),
    )


def _add_analyses() -> None:
    op.create_table(
        "analyses",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "case_id", sa.Uuid(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("release", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("outline_id", sa.Uuid()),
        sa.Column("volume_ml", sa.Float(53)),
        sa.Column("model_answers", JSONB()),
        sa.Column("result", sa.Text()),
        sa.Column("confidence", sa.Float(53)),
        sa.Column("explanation", sa.Text()),
        sa.CheckConstraint(
            "status IN ('analyzing', 'done', 'failed', 'cancelled')", name="known_analysis_status"
        ),
        sa.CheckConstraint(
            "result IN ('glioblastoma', 'astrocytoma', 'oligodendroglioma', 'uncertain', "
            "'no_tumor_detected')",
            name="known_result",
        ),
    )
    op.create_index(
        "one_running_analysis_per_case",
        "analyses",
        ["case_id"],
        unique=True,
        postgresql_where=sa.text("status = 'analyzing'"),
    )
    op.create_index("analyses_of_a_case_by_age", "analyses", ["case_id", "started_at"])


def _add_steps() -> None:
    op.create_table(
        "analysis_steps",
        _analysis_id(),
        sa.Column("step", sa.Text(), primary_key=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "step IN ('check_scans', 'find_tumor', 'identify_type', 'explain')", name="known_step"
        ),
        sa.CheckConstraint(
            "status IN ('waiting', 'running', 'done', 'failed', 'skipped', 'cancelled')",
            name="known_step_status",
        ),
    )


def _add_scans() -> None:
    op.create_table(
        "analysis_scans",
        _analysis_id(),
        sa.Column("scan_type", sa.Text(), primary_key=True),
        sa.Column("scan_id", sa.Uuid(), nullable=False),
        sa.Column("fingerprint", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "scan_type IN ('t1', 't1_contrast', 't2', 'flair')", name="known_analysis_scan_type"
        ),
    )


def _add_jobs() -> None:
    op.create_table(
        "jobs",
        _analysis_id(),
        sa.Column("queue", sa.Text(), nullable=False),
        sa.Column("loan_number", sa.Integer(), nullable=False),
        sa.Column("loan_ends_at", sa.DateTime(timezone=True)),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("queue IN ('outline', 'type')", name="known_queue"),
    )
    op.create_index("oldest_jobs_first", "jobs", ["queue", "added_at"])


def _analysis_id() -> sa.Column[object]:
    """Each of these belongs to one analysis, and goes when it does."""
    return sa.Column(
        "analysis_id",
        sa.Uuid(),
        sa.ForeignKey("analyses.id", ondelete="CASCADE"),
        primary_key=True,
    )


def downgrade() -> None:
    """Undo it."""
    for table in ("release_in_use", "jobs", "analysis_scans", "analysis_steps", "analyses"):
        op.drop_table(table)
