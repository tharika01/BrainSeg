"""Try the app before the first real release: make trial-release, or make stand-in-release."""

import logging
import sys
from collections.abc import Sequence

from brainseg.database.connection import database
from brainseg.releases.in_use import STAND_IN, TRIAL, put_in_use, stand_in_is_allowed

log = logging.getLogger(__name__)

RELEASES = {"trial": TRIAL, "stand-in": STAND_IN}
NOW_IN_USE = {
    TRIAL: "The real outline model is in use, with a made-up tumor type.",
    STAND_IN: "The made-up models are in use.",
}


def main(arguments: Sequence[str]) -> int:
    """Put the named models in use, if this computer allows made-up values."""
    if len(arguments) != 1 or arguments[0] not in RELEASES:
        log.error("Say which models to use: %s", " or ".join(RELEASES))
        return 1
    if not stand_in_is_allowed():
        log.error("These models make values up. To allow them here: export BRAINSEG_STAND_IN=1")
        return 1
    release = RELEASES[arguments[0]]
    with database().transaction("Postgres can't be used. Start it with: make database") as session:
        put_in_use(session, release)
    log.info("%s Start the app in this same terminal: make dev", NOW_IN_USE[release])
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main(sys.argv[1:]))
