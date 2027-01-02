"""The addresses for a case's scans. ADR 0007 describes each one."""

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import contextmanager_in_threadpool, run_in_threadpool

from brainseg.api.dependencies import NII_GZ, report_file_failure_as, send_file
from brainseg.api.errors import ErrorReply
from brainseg.api.scans import uploads
from brainseg.api.scans.contract import Scan, describe_scan
from brainseg.api.scans.slot import NOT_SAVED, Slot

router = APIRouter(
    prefix="/api/cases/{case_id}/scans/{scan_type}",
    tags=["scans"],
    responses={code: {"model": ErrorReply} for code in (404, 422, 500, 503)},
)
OneSlot = Annotated[Slot, Depends()]


@router.put("", responses={code: {"model": ErrorReply} for code in (408, 409, 413)})
async def add_scan(slot: OneSlot, request: Request) -> Scan:
    """Add or replace one scan. The request's body is the file itself, without its name."""
    with report_file_failure_as(NOT_SAVED):
        # Every step that waits for the disk runs in a thread, so other requests carry on.
        async with contextmanager_in_threadpool(slot.files.workspace()) as workspace:
            chosen = workspace / "chosen"
            await uploads.receive(request.stream(), chosen)
            scan = await uploads.check(chosen, slot.case_id, slot.scan_type, workspace / "finished")
            # Someone who pressed Stop during the check doesn't expect the scan to appear later.
            if await request.is_disconnected():
                raise uploads.UploadInterruptedError
            return describe_scan(await run_in_threadpool(slot.fill, scan))


@router.delete(
    "", status_code=HTTPStatus.NO_CONTENT, responses={HTTPStatus.CONFLICT: {"model": ErrorReply}}
)
def remove_scan(slot: OneSlot) -> None:
    """Empty a slot. Doing it twice is harmless."""
    slot.empty()


@router.get("", response_class=Response, responses={200: {"content": {NII_GZ: {}}}})
def full_scan(slot: OneSlot) -> Response:
    """Return the full scan, for the 3D view."""
    return send_file(slot.read_scan(), NII_GZ, slot.file_name)


@router.get("/preview", response_class=Response, responses={200: {"content": {"image/png": {}}}})
def preview(slot: OneSlot) -> Response:
    """Return a scan's small picture."""
    return send_file(slot.read_preview(), "image/png")
