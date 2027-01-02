"""Receive a file someone chose and check it, without holding up anyone else's request."""

import asyncio
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from brainseg.errors import ApiError
from brainseg.scan_files.intake import CleanScan, take_in
from brainseg.scan_files.refusals import BYTES_IN_MB, MAX_FILE_MB, Refusal, RefusedScanError

MAX_FILE_BYTES = MAX_FILE_MB * BYTES_IN_MB
# In seconds. A computer that loses power or its network can't tell us that it has gone.
LONGEST_SILENCE = 60
# A check can need 200 MB of memory for a moment, so only a few run at once. The rest wait here,
# in threads of their own, where they can't block the API's main loop.
CHECKS = ThreadPoolExecutor(max_workers=3, thread_name_prefix="check-scan")


class ScanRefusedError(ApiError):
    """The file can't be used. The reason says what to do about it."""

    def __init__(self, refused: RefusedScanError) -> None:
        too_large = refused.reason is Refusal.TOO_LARGE
        status = (
            HTTPStatus.REQUEST_ENTITY_TOO_LARGE if too_large else HTTPStatus.UNPROCESSABLE_ENTITY
        )
        super().__init__(status, refused.reason.value, refused.message)


class UploadInterruptedError(ApiError):
    """The file stopped coming. Usually nobody is left to read this."""

    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.REQUEST_TIMEOUT,
            "upload_interrupted",
            "The upload didn't finish. Check your connection, then try again.",
        )


async def _arriving(pieces: AsyncIterator[bytes]) -> AsyncIterator[bytes]:
    """Pass on each piece of a file, and say so plainly if they stop coming."""
    while True:
        try:
            async with asyncio.timeout(LONGEST_SILENCE):
                piece = await anext(pieces)
        except StopAsyncIteration:
            return
        except (ClientDisconnect, TimeoutError) as gone:
            raise UploadInterruptedError from gone
        yield piece


async def receive(pieces: AsyncIterator[bytes], place: Path) -> None:
    """Write a file as it arrives, and stop at the size limit."""
    received = 0
    with await run_in_threadpool(place.open, "wb") as file:
        async for piece in _arriving(pieces):
            received += len(piece)
            if received > MAX_FILE_BYTES:
                raise ScanRefusedError(RefusedScanError(Refusal.TOO_LARGE))
            await run_in_threadpool(file.write, piece)


async def check(chosen: Path, clean_copy: Path) -> CleanScan:
    """Check the file and write the clean copy, in a thread."""
    try:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(CHECKS, take_in, chosen, clean_copy)
    except RefusedScanError as refused:
        raise ScanRefusedError(refused) from refused
