"""The addresses for a case's scans. ADR 0007 describes each one."""

from collections.abc import Iterator
from contextlib import contextmanager
from http import HTTPStatus
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response
from starlette.concurrency import run_in_threadpool

from brainseg.cases import scans, uploads
from brainseg.cases.contract import Scan, describe_scan
from brainseg.cases.records import ScanType, scan_file_name
from brainseg.cases.routes import Db
from brainseg.cases.service import CaseNotFoundError, find_case
from brainseg.errors import ApiError, ErrorReply, StorageUnavailableError
from brainseg.file_store import FileStore, file_store
from brainseg.owner import Owner
from brainseg.scans.intake import CleanScan

router = APIRouter(
    prefix="/api/cases/{case_id}/scans/{scan_type}",
    tags=["scans"],
    responses={code: {"model": ErrorReply} for code in (404, 422, 500, 503)},
)
Files = Annotated[FileStore, Depends(file_store)]
NOT_SAVED = "We couldn't save this scan. Please try again."
NOT_REMOVED = "We couldn't remove this scan. Please try again."
NO_PREVIEW = "We couldn't open this picture. Please try again."


class PreviewNotFoundError(ApiError):
    """The slot is empty, or its picture is missing. The row then shows no picture."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.NOT_FOUND, "preview_not_found", "There is no picture of this scan."
        )


@contextmanager
def _files_or(failure: str) -> Iterator[None]:
    """Say `failure` if the disk is full, missing or can't be read."""
    try:
        yield
    except OSError as error:
        raise StorageUnavailableError(failure) from error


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

    def fill(self, finished: Path, clean: CleanScan) -> Scan:
        """Save the files, then point the slot at them, then delete the files they replace."""
        scan_id = uuid4()
        folder = scans.scan_folder(self.case_id, scan_id)
        with _files_or(NOT_SAVED):
            self.files.save(folder, finished)
        try:
            with self.db.transaction(NOT_SAVED) as session:
                case = scans.find_draft(session, self.owner, self.case_id)
                replaced = scans.empty_slot(session, case, self.scan_type)
                scan = scans.fill_slot(session, case, self.scan_type, scan_id, clean)
        except (CaseNotFoundError, scans.NotADraftError):
            self.files.delete(folder)
            raise
        # When Postgres stops answering we can't know whether it saved the record. The files stay,
        # so a slot can never point at nothing. The daily cleanup removes them if it didn't.
        self._delete(replaced)
        return describe_scan(scan)

    def empty(self) -> None:
        """Empty the slot, then delete its files. In this order it never points at nothing."""
        with self.db.transaction(NOT_REMOVED) as session:
            case = scans.find_draft(session, self.owner, self.case_id)
            removed = scans.empty_slot(session, case, self.scan_type)
        self._delete(removed)

    def _delete(self, folders: list[str]) -> None:
        for folder in folders:
            self.files.delete(folder)

    def read_preview(self) -> bytes:
        """Return the small picture."""
        with self.db.transaction(NO_PREVIEW) as session:
            case = find_case(session, self.owner, self.case_id)
            scan = scans.find_scan(session, case, self.scan_type)
        if scan is None:
            raise PreviewNotFoundError
        folder = scans.scan_folder(self.case_id, scan.id)
        with _files_or(NO_PREVIEW):
            try:
                return self.files.read(f"{folder}/{scans.PREVIEW}")
            except FileNotFoundError as error:
                raise PreviewNotFoundError from error


OneSlot = Annotated[Slot, Depends()]


@router.put("", responses={code: {"model": ErrorReply} for code in (408, 409, 413)})
async def add_scan(slot: OneSlot, request: Request) -> Scan:
    """Add or replace one scan. The request's body is the file itself, without its name."""
    with _files_or(NOT_SAVED), slot.files.workspace() as workspace:
        chosen, finished = workspace / "chosen", workspace / "finished"
        finished.mkdir()
        await uploads.receive(request.stream(), chosen)
        name = scan_file_name(slot.case_id, slot.scan_type)
        clean = await uploads.check(chosen, finished / name)
        # Someone who pressed Stop during the check doesn't expect the scan to appear afterwards.
        if await request.is_disconnected():
            raise uploads.UploadInterruptedError
        (finished / scans.PREVIEW).write_bytes(clean.preview)
        return await run_in_threadpool(slot.fill, finished, clean)


@router.delete(
    "", status_code=HTTPStatus.NO_CONTENT, responses={HTTPStatus.CONFLICT: {"model": ErrorReply}}
)
def remove_scan(slot: OneSlot) -> None:
    """Empty a slot. Doing it twice is harmless."""
    slot.empty()


@router.get("/preview", response_class=Response, responses={200: {"content": {"image/png": {}}}})
def preview(slot: OneSlot) -> Response:
    """Return a scan's small picture."""
    # Not kept by the browser, so erasing a scan leaves no picture of it behind.
    return Response(
        slot.read_preview(), media_type="image/png", headers={"Cache-Control": "no-store"}
    )
