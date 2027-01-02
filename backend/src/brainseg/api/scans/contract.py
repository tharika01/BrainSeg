"""What the API sends about one scan."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from brainseg.database.records import ScanRecord, ScanType, scan_file_name


class Scan(BaseModel):
    """One scan in a case."""

    id: UUID
    scan_type: ScanType
    file_name: str
    is_sample: bool
    added_at: datetime
    preview_url: str
    file_url: str


def describe_scan(scan: ScanRecord) -> Scan:
    """Turn a saved scan into what the website receives."""
    kind = ScanType(scan.scan_type)
    return Scan(
        id=scan.id,
        scan_type=kind,
        file_name=scan_file_name(scan.case_id, kind),
        is_sample=scan.is_sample,
        added_at=scan.added_at,
        preview_url=preview_url_of(scan),
        # As with the picture, a new upload has a new address.
        file_url=f"/api/cases/{scan.case_id}/scans/{scan.scan_type}?v={scan.id}",
    )


def preview_url_of(scan: ScanRecord) -> str:
    """Return the address of a scan's small picture."""
    # The ID is new for every upload, so a browser can't keep showing a replaced picture.
    return f"/api/cases/{scan.case_id}/scans/{scan.scan_type}/preview?v={scan.id}"
