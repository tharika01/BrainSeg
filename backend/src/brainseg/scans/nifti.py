"""Read and write NIfTI files, the format MRI scans come in."""

from pathlib import Path
from typing import Any

import nibabel as nib
import numpy as np
import numpy.typing as npt


def load_image(path: Path) -> Any:  # noqa: ANN401 (nibabel does not say what it returns)
    """Open an image. Its values are read only when asked for."""
    return nib.load(path)


def save_image(values: npt.NDArray[Any], affine: npt.NDArray[np.float64], path: Path) -> None:
    """Save values with their position in the head."""
    nib.save(nib.Nifti1Image(values, affine), path)  # type: ignore[no-untyped-call]
