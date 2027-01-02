"""Where a case's files are in the file store."""

from uuid import UUID


def case_folder(case_id: UUID) -> str:
    """Name the folder that holds everything of a case. Full IDs, so two cases can never mix."""
    return f"cases/{case_id}"


def scan_folder(case_id: UUID, scan_id: UUID) -> str:
    """Name the folder that holds one scan's files."""
    return f"{case_folder(case_id)}/{scan_id}"
