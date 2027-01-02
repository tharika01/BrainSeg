"""Check a file and put what we keep of it in a folder. Uploads and the sample both start here."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID, uuid4

from brainseg.database.records import ScanType, scan_file_name
from brainseg.scan_files.intake import CleanScan, take_in

PREVIEW = "preview.png"
# A check can need 200 MB of memory for a moment, so only a few run at once. The rest wait here,
# in threads of their own, where they can't block the API's main loop.
CHECKS = ThreadPoolExecutor(max_workers=3, thread_name_prefix="check-scan")


@dataclass(frozen=True)
class CheckedScan:
    """A scan that passed the checks, and the folder with its clean copy and preview."""

    scan_type: ScanType
    folder: Path
    clean: CleanScan
    id: UUID = field(default_factory=uuid4)


def check_and_clean(chosen: Path, case_id: UUID, scan_type: ScanType, folder: Path) -> CheckedScan:
    """Check the chosen file and fill a new folder, ready to save, or raise RefusedScanError."""
    folder.mkdir()
    clean = take_in(chosen, folder / scan_file_name(case_id, scan_type))
    (folder / PREVIEW).write_bytes(clean.preview)
    return CheckedScan(scan_type, folder, clean)
