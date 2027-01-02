"""The made-up models of release 0, for trying the app without real ones. They study nothing."""

import numpy as np

from brainseg.scan_files.hospital_scans import Outline, Volume

# A perfect ball of about 42 ml: no real tumor looks like this.
RADIUS_MM = 21.6


def find_made_up_tumor(volumes: Volume) -> Outline:
    """Mark the same ball every time, halfway between the middle of the brain and its side."""
    brain: Outline = volumes.any(axis=0)
    places = np.argwhere(brain)
    if not places.size:
        return brain
    lowest, highest = places.min(axis=0), places.max(axis=0)
    center = (lowest + highest) / 2
    center[0] += (highest[0] - lowest[0]) / 4
    distances = np.linalg.norm(places - center, axis=1)
    marked = np.zeros(brain.shape, dtype=np.bool_)
    marked[tuple(places[distances < RADIUS_MM].T)] = True
    return marked
