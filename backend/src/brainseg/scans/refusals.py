"""Why a file can't be used as a scan, in plain words."""

from collections.abc import Sequence
from enum import StrEnum

SIZE = (240, 240, 155)
MAX_FILE_MB = 50
MAX_UNPACKED_MB = 500
BYTES_IN_MB = 1_000_000


class Refusal(StrEnum):
    """The reasons. The website uses these to decide what to do."""

    NOT_A_SCAN = "not_a_scan"
    DAMAGED = "damaged"
    NOT_3D = "not_3d"
    NO_POSITION = "no_position"
    WRONG_SIZE = "wrong_size"
    WRONG_SPACING = "wrong_spacing"
    WRONG_DIRECTION = "wrong_direction"
    BLANK = "blank"
    TOO_LARGE = "too_large"


MESSAGES = {
    Refusal.NOT_A_SCAN: "We can't read this file as a scan. Choose a .nii or .nii.gz file.",
    Refusal.DAMAGED: ("This file looks damaged or incomplete. Export it again, or choose another."),
    Refusal.NOT_3D: "This file isn't a single 3D scan. Choose a file with one scan in it.",
    Refusal.NO_POSITION: (
        "This file is missing the details that tell us left from right and top from bottom. "
        "Export it again, or choose another."
    ),
    Refusal.BLANK: "This scan is blank. Choose another file.",
    Refusal.TOO_LARGE: (
        f"This file is too large. The limit is {MAX_FILE_MB} MB, or {MAX_UNPACKED_MB} MB unpacked."
    ),
}


class RefusedScanError(Exception):
    """A file we can't use, with the reason."""

    def __init__(self, reason: Refusal, message: str | None = None) -> None:
        super().__init__(reason.value)
        self.reason = reason
        self.message = message or MESSAGES[reason]


def _by(numbers: Sequence[float]) -> str:
    return " × ".join(f"{number:.4g}" for number in numbers)


def unlike_our_scans(
    size: Sequence[int] | None, spacing: Sequence[float] | None, *, wrong_direction: bool
) -> RefusedScanError:
    """Name everything that differs at once, so nobody fixes one problem only to meet the next."""
    found: list[tuple[Refusal, str]] = []
    if size:
        needed = _by(SIZE)
        found.append(
            (
                Refusal.WRONG_SIZE,
                f"This scan is {_by(size)} points, but BrainSeg needs {needed}.",
            )
        )
    if spacing:
        points = "Its points" if found else "The points in this scan"
        found.append(
            (
                Refusal.WRONG_SPACING,
                f"{points} are {_by(spacing)} mm apart, "
                "but BrainSeg needs 1 mm in every direction.",
            )
        )
    if wrong_direction:
        scan = "It is also" if found else "This scan is"
        found.append(
            (
                Refusal.WRONG_DIRECTION,
                f"{scan} stored in a direction BrainSeg can't use yet.",
            )
        )
    facts = " ".join(fact for _, fact in found)
    return RefusedScanError(
        found[0][0], f"{facts} {_what_to_choose(size, spacing, wrong_direction)}"
    )


def _what_to_choose(size: object, spacing: object, direction: object) -> str:
    if direction:
        return "Choose a version prepared like your other scans."
    wanted = [name for name, wrong in (("size", size), ("spacing", spacing)) if wrong]
    return f"Choose a version with that {' and '.join(wanted)}."
