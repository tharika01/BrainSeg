"""Pick the fastest processor this computer has."""

import torch


def pick_device() -> torch.device:
    """Return an NVIDIA GPU if there is one, then Apple's GPU, then the CPU."""
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")
