"""Where a case's files are in the file store."""

from uuid import UUID

OUTLINE = "outline.nii.gz"
EVERY_CASE_FOLDER = "cases/*"
# One for each scan, and one for each outline.
EVERY_FILE_FOLDER = "cases/*/*"


def case_folder(case_id: UUID) -> str:
    """Name the folder that holds everything of a case. Full IDs, so two cases can never mix."""
    return f"cases/{case_id}"


def scan_folder(case_id: UUID, scan_id: UUID) -> str:
    """Name the folder that holds one scan's files."""
    return f"{case_folder(case_id)}/{scan_id}"


def outline_folder(case_id: UUID, outline_id: UUID) -> str:
    """Name the folder that holds one outline."""
    return f"{case_folder(case_id)}/{outline_id}"


def file_id_of(folder: str) -> UUID | None:
    """Read the scan's or outline's ID from its folder's name. A folder we didn't make has none."""
    try:
        return UUID(folder.rpartition("/")[2])
    except ValueError:
        return None
