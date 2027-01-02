"""Outline the tumor for every patient. Run with `make outlines`; it resumes where it stopped."""

import logging
from collections.abc import Sequence
from pathlib import Path

from brainseg.device import pick_device
from brainseg.outlines.model import (
    OUTLINES,
    OutlineModel,
    load_outline_model,
    outline_path,
    save_outline,
)
from brainseg.parallel import prepare_ahead
from brainseg.patients.table import PatientRow, read_table
from brainseg.scan_files.hospital_scans import RAW, read_scans

log = logging.getLogger(__name__)


def outline_missing(
    patients: Sequence[PatientRow], model: OutlineModel, raw: Path = RAW, folder: Path = OUTLINES
) -> int:
    """Outline every patient who has no saved outline, and return how many that was."""
    missing = [patient for patient in patients if not outline_path(patient, folder).exists()]
    ready = prepare_ahead(lambda patient: (patient, read_scans(patient, raw)), missing)
    for done, (patient, scans) in enumerate(ready, start=1):
        save_outline(model.whole_tumor(scans.volumes), scans, outline_path(patient, folder))
        if done % 50 == 0:
            log.info("%d of %d", done, len(missing))
    return len(missing)


def main() -> None:
    """Outline every patient in the label table."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    done = outline_missing(read_table(), load_outline_model(pick_device()))
    log.info("Outlined %d patients", done)


if __name__ == "__main__":
    main()
