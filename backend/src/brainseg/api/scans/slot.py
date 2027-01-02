"""Fill, empty and show one slot, in an order where a record never points at missing files."""

from http import HTTPStatus
from uuid import UUID

from brainseg.api.cases.service import CaseNotFoundError, find_case
from brainseg.api.dependencies import Db, Files, report_file_failure_as
from brainseg.api.errors import ApiError
from brainseg.api.owner import Owner
from brainseg.api.scans import service
from brainseg.api.scans.checks import PREVIEW, CheckedScan
from brainseg.database.records import ScanRecord, ScanType
from brainseg.file_store.places import scan_folder

NOT_SAVED = "We couldn't save this scan. Please try again."
NOT_REMOVED = "We couldn't remove this scan. Please try again."
NO_PREVIEW = "We couldn't open this picture. Please try again."


class PreviewNotFoundError(ApiError):
    """The slot is empty, or its picture is missing. The row then shows no picture."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.NOT_FOUND, "preview_not_found", "There is no picture of this scan."
        )


class Slot:
    """One row of one case, and where its records and files are kept."""

    def __init__(
        self, db: Db, files: Files, owner: Owner, case_id: UUID, scan_type: ScanType
    ) -> None:
        self.db = db
        self.files = files
        self.owner = owner
        self.case_id = case_id
        self.scan_type = scan_type

    def fill(self, scan: CheckedScan) -> ScanRecord:
        """Save the files, then point the slot at them, then delete the files they replace."""
        folder = scan_folder(self.case_id, scan.id)
        self.files.save(folder, scan.folder)
        try:
            with self.db.transaction(NOT_SAVED) as session:
                case = service.find_draft(session, self.owner, self.case_id)
                replaced = service.empty_slot(session, case, self.scan_type)
                record = service.fill_slot(case, scan, is_sample=False)
        except (CaseNotFoundError, service.NotADraftError):
            self.files.delete(folder)
            raise
        # When Postgres stops answering we can't know whether it saved the record. The files stay,
        # so a slot can never point at nothing. The daily cleanup removes them if it didn't.
        self._delete(replaced)
        return record

    def empty(self) -> None:
        """Empty the slot, then delete its files. In this order it never points at nothing."""
        with self.db.transaction(NOT_REMOVED) as session:
            case = service.find_draft(session, self.owner, self.case_id)
            removed = service.empty_slot(session, case, self.scan_type)
        self._delete(removed)

    def _delete(self, folders: list[str]) -> None:
        for folder in folders:
            self.files.delete(folder)

    def read_preview(self) -> bytes:
        """Return the small picture."""
        with self.db.transaction(NO_PREVIEW) as session:
            case = find_case(session, self.owner, self.case_id)
            scan = service.find_scan(session, case, self.scan_type)
        if scan is None:
            raise PreviewNotFoundError
        folder = scan_folder(self.case_id, scan.id)
        with report_file_failure_as(NO_PREVIEW):
            try:
                return self.files.read(f"{folder}/{PREVIEW}")
            except FileNotFoundError as error:
                raise PreviewNotFoundError from error
