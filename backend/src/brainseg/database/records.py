"""The tables behind Cases."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from brainseg.database.connection import Record

NAME_LIMIT = 80
# Postgres finds the index below only when a query repeats this condition word for word.
ONLY_BLANK = text("is_blank")


class CaseStatus(StrEnum):
    """Where a case has got to."""

    DRAFT = "draft"
    ANALYZING = "analyzing"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ScanType(StrEnum):
    """The four scans of a case, in the order the page shows them."""

    T1 = "t1"
    T1_CONTRAST = "t1_contrast"
    T2 = "t2"
    FLAIR = "flair"


class AnalysisStatus(StrEnum):
    """Where one analysis has got to. A case shows the status of its newest one."""

    ANALYZING = "analyzing"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Step(StrEnum):
    """The steps of an analysis, in order."""

    CHECK_SCANS = "check_scans"
    FIND_TUMOR = "find_tumor"
    IDENTIFY_TYPE = "identify_type"
    EXPLAIN = "explain"


class StepStatus(StrEnum):
    """Where one step has got to. A skipped step never ran."""

    WAITING = "waiting"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class Result(StrEnum):
    """What an analysis can conclude."""

    GLIOBLASTOMA = "glioblastoma"
    ASTROCYTOMA = "astrocytoma"
    OLIGODENDROGLIOMA = "oligodendroglioma"
    UNCERTAIN = "uncertain"
    NO_TUMOR_DETECTED = "no_tumor_detected"


class UncertainReason(StrEnum):
    """Why an uncertain result names no type."""

    MODELS_DISAGREE = "models_disagree"
    NOT_SURE_ENOUGH = "not_sure_enough"
    TOO_SMALL = "too_small"


class Queue(StrEnum):
    """Which kind of worker a job waits for."""

    OUTLINE = "outline"
    TYPE = "type"


def _one_of(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(value.value) for value in values)})"


def short_name(case_id: UUID) -> str:
    """Name a case after its ID, such as case-7f3a9c."""
    return f"case-{case_id.hex[:6]}"


def scan_file_name(case_id: UUID, scan_type: ScanType) -> str:
    """Name a scan's file, such as case-7f3a9c_t1.nii.gz. What people type never ends up in it."""
    return f"{short_name(case_id)}_{scan_type}.nii.gz"


def outline_file_name(case_id: UUID) -> str:
    """Name an outline's file, such as case-7f3a9c_outline.nii.gz."""
    return f"{short_name(case_id)}_outline.nii.gz"


class CaseRecord(Record):
    """One patient's visit. It holds no patient details."""

    __tablename__ = "cases"
    __table_args__ = (
        CheckConstraint(_one_of("status", CaseStatus), name="known_status"),
        # Two requests can't both leave a blank case, even at the same moment.
        Index("one_blank_case_per_owner", "owner_id", unique=True, postgresql_where=ONLY_BLANK),
        Index("newest_cases_first", "owner_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    owner_id: Mapped[UUID]
    name: Mapped[str] = mapped_column(String(NAME_LIMIT))
    status: Mapped[str] = mapped_column(Text)
    is_blank: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    scans: Mapped[list["ScanRecord"]] = relationship(passive_deletes="all")
    analyses: Mapped[list["AnalysisRecord"]] = relationship(passive_deletes="all")

    @property
    def has_result(self) -> bool:
        """Say whether any analysis gave a result, even if a later one failed."""
        return any(analysis.result for analysis in self.analyses)

    @classmethod
    def blank(cls, owner_id: UUID) -> "CaseRecord":
        """Describe a new draft that nobody has used yet."""
        case_id = uuid4()
        return cls(
            id=case_id,
            owner_id=owner_id,
            name=short_name(case_id),
            status=CaseStatus.DRAFT,
            is_blank=True,
            created_at=datetime.now(UTC),
        )


class ScanRecord(Record):
    """One scan in one slot of a case. A replacement is a new record with a new ID."""

    __tablename__ = "scans"
    __table_args__ = (
        CheckConstraint(_one_of("scan_type", ScanType), name="known_scan_type"),
        UniqueConstraint("case_id", "scan_type", name="one_scan_per_slot"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    case_id: Mapped[UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    scan_type: Mapped[str] = mapped_column(Text)
    # The same for the same scan, however its file was packed.
    fingerprint: Mapped[str] = mapped_column(Text)
    # Where the scan's grid sits in the head: three rows of four numbers, in millimetres.
    position: Mapped[list[float]] = mapped_column(ARRAY(Float(53)))
    is_sample: Mapped[bool]
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AnalysisRecord(Record):
    """One run of the models on a case's four scans. A rerun is a new record."""

    __tablename__ = "analyses"
    __table_args__ = (
        CheckConstraint(_one_of("status", AnalysisStatus), name="known_analysis_status"),
        CheckConstraint(_one_of("result", Result), name="known_result"),
        CheckConstraint(
            _one_of("uncertain_because", UncertainReason), name="known_uncertain_reason"
        ),
        # Two requests can't both leave one running, even at the same moment.
        Index(
            "one_running_analysis_per_case",
            "case_id",
            unique=True,
            postgresql_where=text("status = 'analyzing'"),
        ),
        Index("analyses_of_a_case_by_age", "case_id", "started_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    case_id: Mapped[UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    # Chosen once, at Start, so every worker uses the same set of models.
    release: Mapped[int]
    status: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The workers fill in the rest as they go.
    outline_id: Mapped[UUID | None]
    volume_ml: Mapped[float | None] = mapped_column(Float(53))
    model_answers: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB(none_as_null=True))
    result: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[float | None] = mapped_column(Float(53))
    uncertain_because: Mapped[str | None] = mapped_column(Text)
    # The smallest tumor this release's type models learned from.
    size_limit_ml: Mapped[float | None] = mapped_column(Float(53))
    explanation: Mapped[str | None] = mapped_column(Text)
    steps: Mapped[list["StepRecord"]] = relationship(passive_deletes="all")
    scans: Mapped[list["AnalysisScanRecord"]] = relationship(passive_deletes="all")


class StepRecord(Record):
    """One of an analysis's four steps."""

    __tablename__ = "analysis_steps"
    __table_args__ = (
        CheckConstraint(_one_of("step", Step), name="known_step"),
        CheckConstraint(_one_of("status", StepStatus), name="known_step_status"),
    )

    analysis_id: Mapped[UUID] = mapped_column(
        ForeignKey("analyses.id", ondelete="CASCADE"), primary_key=True
    )
    step: Mapped[str] = mapped_column(Text, primary_key=True)
    status: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AnalysisScanRecord(Record):
    """Which scan an analysis used. It stays true after the case's own scan is replaced."""

    __tablename__ = "analysis_scans"
    __table_args__ = (
        CheckConstraint(_one_of("scan_type", ScanType), name="known_analysis_scan_type"),
    )

    analysis_id: Mapped[UUID] = mapped_column(
        ForeignKey("analyses.id", ondelete="CASCADE"), primary_key=True
    )
    scan_type: Mapped[str] = mapped_column(Text, primary_key=True)
    # Not a foreign key, because the scan itself may be deleted later.
    scan_id: Mapped[UUID]
    fingerprint: Mapped[str] = mapped_column(Text)


class JobRecord(Record):
    """Work waiting for a worker. An analysis has at most one job, and none once it ends."""

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint(_one_of("queue", Queue), name="known_queue"),
        Index("oldest_jobs_first", "queue", "added_at"),
    )

    analysis_id: Mapped[UUID] = mapped_column(
        ForeignKey("analyses.id", ondelete="CASCADE"), primary_key=True
    )
    queue: Mapped[str] = mapped_column(Text)
    # A worker borrows a job. Each loan has the next number, and only the newest may save.
    loan_number: Mapped[int]
    loan_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class WorkerReportRecord(Record):
    """When any worker of one kind last said that it is alive."""

    __tablename__ = "worker_reports"
    __table_args__ = (CheckConstraint(_one_of("queue", Queue), name="known_reporting_queue"),)

    queue: Mapped[str] = mapped_column(Text, primary_key=True)
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ReleaseInUseRecord(Record):
    """The release new analyses use. The table has one row, or none before the first choice."""

    __tablename__ = "release_in_use"
    __table_args__ = (
        CheckConstraint("is_only_row", name="one_release_in_use"),
        CheckConstraint("release >= 0", name="release_is_not_negative"),
    )

    is_only_row: Mapped[bool] = mapped_column(primary_key=True, default=True)
    release: Mapped[int]
    chosen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
