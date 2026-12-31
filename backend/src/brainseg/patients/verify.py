"""Check the real label table and hospital files. Run with `make verify-data`."""

import csv
import hashlib
import logging
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from brainseg.paths import DATA
from brainseg.patients.table import LABEL_TABLE, table_version

CHECKSUMS = DATA / "derived" / "raw-checksums.txt"
# From ADR 0001, typed here by hand so a mistake in the label code cannot hide itself.
EXPECTED = {
    ("UCSF", "Glioblastoma"): 368,
    ("UCSF", "Astrocytoma"): 84,
    ("UCSF", "Oligodendroglioma"): 13,
    ("UCSF", ""): 30,
    ("UTSW", "Glioblastoma"): 364,
    ("UTSW", "Astrocytoma"): 77,
    ("UTSW", "Oligodendroglioma"): 63,
    ("UTSW", ""): 121,
}
EXPECTED_FLAGS = {"UCSF": 4, "UTSW": 43}

log = logging.getLogger(__name__)
Row = dict[str, str]


def count_problems(rows: list[Row]) -> list[str]:
    """List every way the counts differ from the agreed ones."""
    problems = []
    found = Counter((row["hospital"], row["tumor_type"]) for row in rows)
    if found != EXPECTED:
        problems.append(f"Label counts are {dict(found)}")
    flags = Counter(row["hospital"] for row in rows if row["flag"])
    if flags != EXPECTED_FLAGS:
        problems.append(f"Flag counts are {dict(flags)}")
    return problems


def split_problems(rows: list[Row]) -> list[str]:
    """List every patient whose place in the split breaks a rule."""
    problems = []
    if len({row["patient_id"] for row in rows}) != len(rows):
        problems.append("A patient has more than one row")
    expected_folds = {"development": set("01234"), "final test": {""}, "unlabelled": {""}}
    for group, folds in expected_folds.items():
        if {row["fold"] for row in rows if row["group"] == group} != folds:
            problems.append(f"The {group} set has the wrong folds")
    if any((row["group"] == "unlabelled") != (row["tumor_type"] == "") for row in rows):
        problems.append("A patient's group does not match their label")
    return problems


def _checksum(path: Path) -> str:
    with path.open("rb") as file:
        return f"{hashlib.file_digest(file, 'sha256').hexdigest()}  {path.relative_to(DATA)}"


def checksum_problems() -> list[str]:
    """Compare every hospital file with its first recorded checksum."""
    files = sorted(
        path
        for folder in ("labels", "raw")
        for path in (DATA / folder).rglob("*")
        if path.is_file() and path.name != ".DS_Store"
    )
    with ThreadPoolExecutor(6) as pool:
        now = list(pool.map(_checksum, files))
    if not CHECKSUMS.exists():
        CHECKSUMS.write_text("\n".join(now), encoding="utf-8")
        log.info("Recorded %d hospital files for later checks", len(now))
        return []
    changed = set(now) ^ set(CHECKSUMS.read_text(encoding="utf-8").splitlines())
    return [f"{len(changed)} hospital file entries differ from the first record"] * bool(changed)


def main() -> None:
    """Report every problem found, and fail if there are any."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with LABEL_TABLE.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    for group in ("development", "final test"):
        counts = Counter((r["hospital"], r["tumor_type"]) for r in rows if r["group"] == group)
        log.info("%s: %s", group, {" ".join(key): n for key, n in sorted(counts.items())})
    folds = Counter((r["fold"], r["tumor_type"]) for r in rows if r["fold"])
    log.info("folds: %s", {" ".join(key): n for key, n in sorted(folds.items())})
    problems = count_problems(rows) + split_problems(rows) + checksum_problems()
    log.info("Label table version %s, %d patients", table_version(), len(rows))
    if problems:
        sys.exit("\n".join(problems))
    log.info("All data checks passed")


if __name__ == "__main__":
    main()
