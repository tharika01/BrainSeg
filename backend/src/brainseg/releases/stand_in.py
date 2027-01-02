"""Use made-up models, to build and try the app without real ones: make stand-in-release."""

import logging
import sys

from brainseg.database.connection import database
from brainseg.releases.in_use import STAND_IN, put_in_use, stand_in_is_allowed

log = logging.getLogger(__name__)


def main() -> int:
    """Put the made-up models in use, if this computer allows them."""
    if not stand_in_is_allowed():
        log.error("These models make values up. To allow them here: export BRAINSEG_STAND_IN=1")
        return 1
    with database().transaction("Postgres can't be used. Start it with: make database") as session:
        put_in_use(session, STAND_IN)
    log.info("The made-up models are in use. Start the app in this same terminal: make dev")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main())
