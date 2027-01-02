"""Which release new analyses use. Postgres is the only place that says so (ADR 0008)."""

import os
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from brainseg.database.records import ReleaseInUseRecord

# Made-up models, for building and testing the app. Real releases count from 1.
STAND_IN = 0


def stand_in_is_allowed() -> bool:
    """Say whether this program may use the made-up models. Nobody gets them by accident."""
    return os.environ.get("BRAINSEG_STAND_IN") == "1"


def find_in_use(session: Session) -> int | None:
    """Return the release new analyses use, if there is one this program may use."""
    chosen = session.get(ReleaseInUseRecord, True)
    if chosen is None or (chosen.release == STAND_IN and not stand_in_is_allowed()):
        return None
    return chosen.release


def put_in_use(session: Session, release: int) -> None:
    """Use this release for every analysis started from now on."""
    session.merge(
        ReleaseInUseRecord(is_only_row=True, release=release, chosen_at=datetime.now(UTC))
    )
