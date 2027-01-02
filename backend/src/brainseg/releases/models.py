"""Load the models of a release. Each worker loads only the ones it runs."""

from collections.abc import Callable
from dataclasses import dataclass

from brainseg.device import pick_device
from brainseg.outlines.model import WEIGHTS, WrongWeightsError, load_outline_model
from brainseg.releases import made_up
from brainseg.releases.decision import Confidences, Rule
from brainseg.releases.in_use import TRIAL, made_up_in, stand_in_is_allowed
from brainseg.scan_files.hospital_scans import Outline, Volume

# Takes four scans in SCAN_ORDER, and returns the whole tumor: one answer for every point.
type FindTumor = Callable[[Volume], Outline]
# Takes the same scans and that outline. Its answer is already adjusted, as ADR 0004 explains.
type IdentifyType = Callable[[Volume, Outline], Confidences]


@dataclass(frozen=True)
class TypeModels:
    """What a release gives the type worker: two models, and the rule that joins their answers."""

    radiomics: IdentifyType
    densenet: IdentifyType
    rule: Rule


class ReleaseNotReadyError(Exception):
    """This computer can't use that release. The message says why, and is safe to log."""


def load_tumor_finder(release: int) -> FindTumor:
    """Return what finds the tumor in a release."""
    _check_known(release)
    return _real_tumor_finder() if release == TRIAL else made_up.find_made_up_tumor


def load_type_models(release: int) -> TypeModels:
    """Return what identifies the type in a release."""
    _check_known(release)
    return TypeModels(made_up.ask_radiomics, made_up.ask_densenet, made_up.RULE)


def _real_tumor_finder() -> FindTumor:
    try:
        return load_outline_model(pick_device(), WEIGHTS).whole_tumor
    except FileNotFoundError as error:
        raise ReleaseNotReadyError(
            "the outline model's file, model.pt, isn't in the data folder"
        ) from error
    except WrongWeightsError as error:
        raise ReleaseNotReadyError("the outline model's file isn't the one we tested") from error


def _check_known(release: int) -> None:
    if made_up_in(release) is None:
        # Saving and loading real releases comes with issue #62.
        raise ReleaseNotReadyError("there is no such release on this computer")
    if not stand_in_is_allowed():
        raise ReleaseNotReadyError("made-up models need BRAINSEG_STAND_IN=1")
