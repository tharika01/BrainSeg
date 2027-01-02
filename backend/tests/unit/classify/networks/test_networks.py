import numpy as np
import pytest
import torch

from brainseg.classify.networks.network import (
    answer,
    build_network,
    type_costs,
    vary,
)
from brainseg.classify.networks.train import NETWORKS

CPU = torch.device("cpu")


@pytest.mark.parametrize("name", NETWORKS)
def test_both_networks_take_our_cubes_and_answer_for_three_types(name: str) -> None:
    network = build_network(name)

    confidence = answer(network, torch.zeros(1, 5, 32, 32, 32), CPU)

    assert confidence.shape == (1, 3)
    assert confidence.sum() == pytest.approx(1)


def test_a_rare_type_costs_more_in_proportion() -> None:
    costs = type_costs(np.array([0] * 80 + [1] * 16 + [2] * 8))

    assert (costs[2] / costs[0]).item() == pytest.approx(10)
    assert (costs[1] / costs[0]).item() == pytest.approx(5)


def test_varying_moves_scans_and_outline_together_and_keeps_the_background() -> None:
    cubes = torch.zeros(6, 5, 24, 24, 24)
    cubes[:, :, 4:12, 6:18, 6:18] = 1

    varied = vary(cubes, torch.Generator().manual_seed(0))

    assert varied.shape == cubes.shape
    assert not torch.equal(varied, cubes)
    outside = varied[:, 4] == 0
    for scan in range(4):
        assert not varied[:, scan][outside].any()
        assert (varied[:, scan][~outside] != 0).all()
    # Some views are mirrored left to right, and none front to back or top to bottom.
    where = [torch.nonzero(outline > 0.5).float().mean(dim=0) for outline in varied[:, 4]]
    assert min(place[0] for place in where) < 11
    assert max(place[0] for place in where) > 13
    assert all(abs(place[axis] - 11.5) < 3 for place in where for axis in (1, 2))
