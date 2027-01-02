"""What the Cases API sends. The website's types are generated from these classes."""

from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from brainseg.cases.records import CaseRecord, CaseStatus


class ScanType(StrEnum):
    """The four scans of a case, in the order the page shows them."""

    T1 = "t1"
    T1_CONTRAST = "t1_contrast"
    T2 = "t2"
    FLAIR = "flair"


class Scan(BaseModel):
    """One scan in a case."""

    id: UUID
    scan_type: ScanType
    file_name: str
    is_sample: bool
    added_at: datetime
    preview_url: str


class ScanProblem(BaseModel):
    """Something that keeps saved scans from being used together."""

    code: Literal["same_scan_twice", "scans_do_not_line_up"]
    scan_types: list[ScanType]
    message: str


class Case(BaseModel):
    """A case, with the same fields at every status."""

    id: UUID
    name: str
    status: CaseStatus
    created_at: datetime
    scans: list[Scan]
    missing_scans: list[ScanType]
    scan_problems: list[ScanProblem]
    can_add_sample: bool


def describe_case(record: CaseRecord) -> Case:
    """Turn a saved case into what the website receives."""
    return Case(
        id=record.id,
        name=record.name,
        status=CaseStatus(record.status),
        created_at=record.created_at,
        scans=[],
        missing_scans=list(ScanType),
        scan_problems=[],
        can_add_sample=False,
    )
