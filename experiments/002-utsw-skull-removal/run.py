# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["nibabel==5.5.0", "numpy"]
# ///
"""Measure how much tumor each of UTSW's two skull-removal versions cuts away."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import nibabel as nib
import numpy as np

SCANS = Path(__file__).parents[2] / "data/raw/utsw-glioma"
# Each scan type, as named in the FeTS version and in the ANTs version.
PAIRS = [
    ("brain_t1", "brain_t1_ants"),
    ("brain_t1ce", "brain_t1ce_ants"),
    ("brain_t2", "brain_t2_ants"),
    ("brain_flair", "brain_fl_ants"),
]


def read_scan(folder: Path, name: str) -> np.ndarray:
    """Read one scan of a patient."""
    return nib.load(folder / f"{name}.nii.gz").get_fdata(dtype=np.float32)


def compare(folder: Path) -> tuple[bool, list[float] | None]:
    """Say whether shared points match, and the share of tumor lost by each version."""
    same = True
    for fets_name, ants_name in PAIRS:
        fets, ants = read_scan(folder, fets_name), read_scan(folder, ants_name)
        shared = (fets != 0) & (ants != 0)
        same = same and bool(np.array_equal(fets[shared], ants[shared]))
        if fets_name == "brain_t1":
            brains = [fets != 0, ants != 0, (fets != 0) | (ants != 0)]
    outline = folder / "rtumorseg_manual_correction.nii.gz"
    if not outline.exists():
        return same, None
    tumor = np.asarray(nib.load(outline).dataobj) > 0
    return same, [1 - float((tumor & brain).sum() / tumor.sum()) for brain in brains]


def main() -> None:
    """Print a Markdown table for every UTSW patient with a hand-corrected outline."""
    folders = sorted(path for path in SCANS.iterdir() if path.is_dir())
    with ProcessPoolExecutor(8) as pool:
        results = list(pool.map(compare, folders, chunksize=4))
    lost = np.array([shares for _, shares in results if shares])
    print(f"Shared points identical in {sum(same for same, _ in results)} of {len(folders)}.")
    print(f"Hand-corrected outlines: {len(lost)}.\n")
    print("| Version | Over 5% | Over 10% | Over 20% | Average | Most |")
    print("|---|---|---|---|---|---|")
    for column, name in enumerate(["FeTS only", "ANTs only", "Combined"]):
        share = lost[:, column]
        over = " | ".join(str((share > limit).sum()) for limit in (0.05, 0.1, 0.2))
        print(f"| {name} | {over} | {share.mean():.1%} | {share.max():.0%} |")


if __name__ == "__main__":
    main()
