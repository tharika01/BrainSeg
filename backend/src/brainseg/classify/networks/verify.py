"""Check that each network can learn at all. Run with `make verify-networks` before training."""

import logging
import sys

import numpy as np
import torch
from torch.nn.functional import cross_entropy

from brainseg.classify.networks.cubes import read_cubes
from brainseg.classify.networks.network import (
    Settings,
    answer,
    build_network,
    train_network,
    type_costs,
)
from brainseg.classify.networks.train import NETWORKS
from brainseg.classify.scoring.answers import TYPES, development_patients, type_places
from brainseg.device import pick_device
from brainseg.patients.table import PatientRow, read_table

PER_TYPE = 4
# The loss of an even guess over three types is the logarithm of 3, about 1.1.
FIRST_LOSS = float(np.log(len(TYPES)))
MEMORIZE_EPOCHS = 60

log = logging.getLogger(__name__)


def sample(patients: list[PatientRow]) -> list[PatientRow]:
    """Pick the first few patients of each type."""
    return [
        patient
        for tumor_type in TYPES
        for patient in [p for p in patients if p.tumor_type is tumor_type][:PER_TYPE]
    ]


def check(name: str, cubes: torch.Tensor, types: np.ndarray, device: torch.device) -> list[str]:
    """List everything wrong with one network."""
    problems = []
    torch.manual_seed(0)
    network = build_network(name).to(device)
    with torch.inference_mode():
        said = network(cubes.to(device).float())
        costs = type_costs(types).to(device)
        first = cross_entropy(said, torch.from_numpy(types).to(device), weight=costs).item()
    log.info("%s: first loss %.2f, expected about %.2f", name, first, FIRST_LOSS)
    if abs(first - FIRST_LOSS) > 0.4:  # noqa: PLR2004 (random starting weights vary)
        problems.append(f"{name}: the first loss is not an even guess")

    settings = Settings(name, epochs=MEMORIZE_EPOCHS, batch=6, vary=False)
    network, losses = train_network(cubes, types, settings, device, np.arange(len(types)))
    confidence = answer(network, cubes, device)
    right = int((confidence.argmax(axis=1) == types).sum())
    log.info("%s: memorized %d of %d, last loss %.3f", name, right, len(types), losses[-1])
    if right < len(types):
        problems.append(f"{name}: could not memorize {len(types)} patients")

    on_cpu = answer(network.cpu(), cubes, torch.device("cpu"))
    difference = float(np.abs(on_cpu - confidence).max())
    log.info("%s: largest change in confidence on the CPU %.5f", name, difference)
    if difference > 0.01:  # noqa: PLR2004 (one point of confidence)
        problems.append(f"{name}: answers depend on the processor")
    return problems


def main() -> None:
    """Check both networks on a dozen real patients."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("brainseg.classify.networks.network").setLevel(logging.WARNING)
    patients, cubes = read_cubes(sample(development_patients(read_table())))
    device, types = pick_device(), type_places(patients)
    problems = [p for name in NETWORKS for p in check(name, cubes, types, device)]
    if problems:
        sys.exit("\n".join(problems))
    log.info("Both networks can learn")


if __name__ == "__main__":
    main()
