"""Load the models of a release. Each worker loads only the ones it runs."""

from collections.abc import Callable

from brainseg.releases.in_use import STAND_IN, stand_in_is_allowed
from brainseg.releases.made_up import find_made_up_tumor
from brainseg.scan_files.hospital_scans import Outline, Volume

# Takes four scans in SCAN_ORDER, and returns the whole tumor: one answer for every point.
type FindTumor = Callable[[Volume], Outline]


class ReleaseNotReadyError(Exception):
    """This computer can't use that release. The message says why, and is safe to log."""


def load_tumor_finder(release: int) -> FindTumor:
    """Return what finds the tumor in a release."""
    _check_known(release)
    return find_made_up_tumor


def _check_known(release: int) -> None:
    if release != STAND_IN:
        # Saving and loading real releases comes with issue #62.
        raise ReleaseNotReadyError("there is no such release on this computer")
    if not stand_in_is_allowed():
        raise ReleaseNotReadyError("made-up models need BRAINSEG_STAND_IN=1")
