"""Check scans: read an analysis's four scans, and make sure nothing happened to them."""

from collections.abc import Sequence
from uuid import UUID

from brainseg.database.records import AnalysisScanRecord, ScanType, scan_file_name
from brainseg.file_store.places import scan_folder
from brainseg.file_store.store import FileStore
from brainseg.scan_files.hospital_scans import Scans, for_models
from brainseg.scan_files.intake import SavedScan, position_of, read_back
from brainseg.scan_files.line_up import all_line_up
from brainseg.scan_files.refusals import RefusedScanError

# The order every model was trained on: SCAN_ORDER, in the words of our records.
MODEL_ORDER = (ScanType.T1_CONTRAST, ScanType.T1, ScanType.T2, ScanType.FLAIR)


class UnusableScansError(Exception):
    """A saved scan is missing or damaged. Trying again can't help."""


def read_saved_scans(files: FileStore, case_id: UUID, used: Sequence[AnalysisScanRecord]) -> Scans:
    """Return the four scans an analysis uses, ready for the models."""
    records = {ScanType(record.scan_type): record for record in used}
    if set(records) != set(ScanType):
        raise UnusableScansError("There aren't four scans")
    scans = [_read(files, case_id, records[kind]) for kind in MODEL_ORDER]
    if not all_line_up([position_of(scan.affine) for scan in scans]):
        raise UnusableScansError("The scans don't line up")
    return Scans(for_models([scan.values for scan in scans]), scans[0].affine)


def _read(files: FileStore, case_id: UUID, record: AnalysisScanRecord) -> SavedScan:
    kind = ScanType(record.scan_type)
    place = f"{scan_folder(case_id, record.scan_id)}/{scan_file_name(case_id, kind)}"
    try:
        scan = read_back(files.read(place))
    except FileNotFoundError as error:
        raise UnusableScansError(f"The {kind} file is missing") from error
    except RefusedScanError as error:
        raise UnusableScansError(f"The {kind} file is damaged") from error
    if scan.fingerprint != record.fingerprint:
        raise UnusableScansError(f"The {kind} file has changed since it was added")
    return scan
