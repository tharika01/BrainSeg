"""Where a case's files are in the file store."""

from uuid import UUID

EVERY_CASE_FOLDER = "cases/*"
EVERY_SCAN_FOLDER = "cases/*/*"


def case_folder(case_id: UUID) -> str:
    """Name the folder that holds everything of a case. Full IDs, so two cases can never mix."""
    return f"cases/{case_id}"


def scan_folder(case_id: UUID, scan_id: UUID) -> str:
    """Name the folder that holds one scan's files."""
    return f"{case_folder(case_id)}/{scan_id}"


def scan_id_of(folder: str) -> UUID | None:
    """Read the scan's ID from its folder's name. A folder we didn't make has none."""
    try:
        return UUID(folder.rpartition("/")[2])
    except ValueError:
        return None
