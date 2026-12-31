"""Train an image network to name the type from a cube around the tumor (ADR 0003)."""

import logging
import math
import time
from dataclasses import dataclass

import numpy as np
import torch
from monai.networks.nets.densenet import DenseNet121
from monai.networks.nets.resnet import resnet18
from torch.nn.functional import affine_grid, cross_entropy, grid_sample

from brainseg.classify.scoring.answers import TYPES, Numbers, Places

# Four scans and the outline.
LAYERS = 5
SCAN_LAYERS = 4
LARGEST_TURN = math.radians(15)
BRIGHTNESS_CHANGE = 0.1

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Settings:
    """Everything that decides how a network is trained. Both networks get the same."""

    network: str
    epochs: int = 50
    batch: int = 8
    top_learning_rate: float = 1e-3
    weight_decay: float = 1e-2
    seed: int = 0
    vary: bool = True


def build_network(name: str) -> torch.nn.Module:
    """Create an untrained network."""
    if name == "ResNet-18":
        # Halving the first layer's output in every direction makes training far faster on a Mac.
        return resnet18(
            spatial_dims=3, n_input_channels=LAYERS, num_classes=len(TYPES), conv1_t_stride=2
        )
    if name == "DenseNet-121":
        return DenseNet121(spatial_dims=3, in_channels=LAYERS, out_channels=len(TYPES))
    raise ValueError(f"Unknown network: {name}")


def type_costs(types: Places) -> torch.Tensor:
    """Make a mistake cost more on a rarer type, so each type matters equally in total."""
    counts = np.bincount(types, minlength=len(TYPES))
    return torch.tensor(len(types) / (len(TYPES) * counts), dtype=torch.float32)


def _turns(number: int, luck: torch.Generator) -> torch.Tensor:
    """Return random small turns about all three axes, half of them mirrored left to right."""
    angles = (torch.rand(number, 3, generator=luck) * 2 - 1) * LARGEST_TURN
    turns = torch.eye(3).repeat(number, 1, 1)
    for axis, (i, j) in enumerate([(1, 2), (0, 2), (0, 1)]):
        turn = torch.eye(3).repeat(number, 1, 1)
        cos, sin = angles[:, axis].cos(), angles[:, axis].sin()
        turn[:, i, i], turn[:, j, j] = cos, cos
        turn[:, i, j], turn[:, j, i] = -sin, sin
        turns = turns @ turn
    # The sampling grid counts axes backwards, so left to right, the first axis, comes last.
    turns[torch.rand(number, generator=luck) < 0.5] *= torch.tensor([1.0, 1.0, -1.0])  # noqa: PLR2004 (half)
    return turns


def vary(cubes: torch.Tensor, luck: torch.Generator) -> torch.Tensor:
    """Turn, mirror and brighten each cube a little, so no two views are the same."""
    number = len(cubes)
    places = torch.cat([_turns(number, luck), torch.zeros(number, 3, 1)], dim=2)
    grid = affine_grid(places, list(cubes.shape), align_corners=False).to(cubes.device)
    turned = grid_sample(cubes, grid, align_corners=False)
    scale, shift = (
        (torch.rand(number, SCAN_LAYERS, 1, 1, 1, generator=luck) * 2 - 1).to(cubes.device)
        * BRIGHTNESS_CHANGE
        for _ in range(2)
    )
    scans = turned[:, :SCAN_LAYERS]
    # Background must stay 0, so only the brain is shifted.
    brighter = scans * (1 + scale) + shift * (scans != 0)
    return torch.cat([brighter, turned[:, SCAN_LAYERS:]], dim=1)


def train_network(
    cubes: torch.Tensor, types: Places, settings: Settings, device: torch.device, rows: Places
) -> tuple[torch.nn.Module, list[float]]:
    """Train one network from scratch on some rows, and return it with each epoch's loss."""
    torch.manual_seed(settings.seed)
    luck = torch.Generator().manual_seed(settings.seed)
    network = build_network(settings.network).to(device)
    costs, answers = type_costs(types[rows]).to(device), torch.from_numpy(types)
    steps = max(1, len(rows) // settings.batch)
    improver = torch.optim.AdamW(
        network.parameters(), lr=settings.top_learning_rate, weight_decay=settings.weight_decay
    )
    # Starts gently, speeds up, then slows to settle.
    pace = torch.optim.lr_scheduler.OneCycleLR(
        improver, settings.top_learning_rate, total_steps=steps * settings.epochs
    )
    losses = []
    for epoch in range(settings.epochs):
        started, total = time.monotonic(), 0.0
        network.train()
        order = torch.randperm(len(rows), generator=luck)[: steps * settings.batch]
        for chosen in torch.from_numpy(rows)[order].split(settings.batch):
            batch = cubes[chosen].to(device).float()
            batch = vary(batch, luck) if settings.vary else batch
            loss = cross_entropy(network(batch), answers[chosen].to(device), weight=costs)
            improver.zero_grad()
            loss.backward()
            improver.step()
            pace.step()
            total += loss.item()
        losses.append(total / steps)
        log.info("epoch %d: loss %.3f, %.0f s", epoch + 1, losses[-1], time.monotonic() - started)
    return network, losses


def answer(network: torch.nn.Module, cubes: torch.Tensor, device: torch.device) -> Numbers:
    """Return the network's confidence in each type, for each cube."""
    network.eval()
    with torch.inference_mode():
        parts = [network(part.to(device).float()).softmax(dim=1).cpu() for part in cubes.split(8)]
    confidence: Numbers = torch.cat(parts).double().numpy()
    return confidence
