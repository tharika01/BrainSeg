# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["torch==2.15.0", "monai==1.6.2", "nibabel==5.5.0", "numpy"]
# ///
"""Compare MONAI's pretrained tumor outline with the hospital's on a sample of patients."""

import argparse
import csv
import random
from collections import defaultdict
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import nibabel as nib
import numpy as np
import torch
from monai.inferers import sliding_window_inference
from monai.networks.nets import SegResNet

DATA = Path(__file__).parents[2] / "data"
PER_TYPE = 12
# A few scans have a background of about 0.005 instead of 0, which the model would read as brain.
BACKGROUND_BELOW = 0.01


@dataclass
class Patient:
    """One patient's scans, prepared for the model, and the hospital's outline."""

    tumor_type: str
    truth: np.ndarray
    scans: dict[str, torch.Tensor]


@dataclass
class Score:
    """How the model's outline compares with the hospital's for one patient."""

    tumor_type: str
    version: str
    whole: float
    core: float | None
    core_ml: tuple[float, float]


def read_table(name: str, delimiter: str) -> list[dict[str, str]]:
    """Read one of the hospitals' tables."""
    with (DATA / "labels" / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file, delimiter=delimiter))


def ucsf_type(row: dict[str, str]) -> str | None:
    """Name the type for a UCSF row, or None when the genes do not settle it."""
    diagnosis = row["Final pathologic diagnosis (WHO 2021)"]
    if diagnosis.startswith("Glioblastoma"):
        return "Glioblastoma"
    if diagnosis.startswith("Oligodendroglioma"):
        return "Oligodendroglioma"
    tested = "IDH-mutant" in diagnosis and row["1p/19q"] == "intact"
    return "Astrocytoma" if tested else None


def utsw_type(row: dict[str, str]) -> str | None:
    """Name the type for a UTSW row, or None when the genes do not settle it."""
    if row["IDH"] == "mutated":
        types = {"co-deleted": "Oligodendroglioma", "non co-deleted": "Astrocytoma"}
        return types.get(row["1p19Q CODEL"])
    wildtype = row["IDH"] == "wild type" and row["1p19Q CODEL"] != "co-deleted"
    return "Glioblastoma" if wildtype and row["Tumor Type"] == "GLIOBLASTOMA" else None


def candidates(hospital: str) -> Iterator[tuple[str | None, str]]:
    """List every patient with a usable outline, and their type."""
    if hospital == "ucsf":
        for row in read_table("UCSF-PDGM-metadata_v5.csv", ","):
            name = f"UCSF-PDGM-{int(row['ID'].split('-')[2].split('_')[0]):04d}"
            if "_FU" not in row["ID"]:
                yield ucsf_type(row), name
    else:
        for row in read_table("UTSW_Glioma_Clinical_Data_2.tsv", "\t"):
            # The other outlines were drawn by software, so they are no check on software.
            if row["Manually Refined Segmentation"] == "Yes":
                yield utsw_type(row), row["Subject ID"]


def choose(hospital: str) -> list[tuple[str, str]]:
    """Pick the same random patients of each type on every run."""
    by_type: dict[str, list[str]] = defaultdict(list)
    for tumor_type, name in candidates(hospital):
        if tumor_type:
            by_type[tumor_type].append(name)
    rng = random.Random(7)
    return [
        (kind, name) for kind in sorted(by_type) for name in rng.sample(by_type[kind], PER_TYPE)
    ]


def read_scan(path: Path) -> np.ndarray:
    """Read one scan, with stray tiny or negative values set to background."""
    scan = nib.load(path).get_fdata(dtype=np.float32)
    scan[scan < BACKGROUND_BELOW] = 0
    return scan


def prepare(scans: list[np.ndarray]) -> torch.Tensor:
    """Give each scan's brain an average of 0 and a spread of 1, as the model expects."""
    stacked = np.stack(scans)
    for scan in stacked:
        brain = scan != 0
        scan[brain] = (scan[brain] - scan[brain].mean()) / scan[brain].std()
    return torch.from_numpy(stacked)[None]


def load_ucsf(tumor_type: str, name: str) -> Patient:
    """Load one UCSF patient. The scan order is the one the model was trained on."""
    folder = DATA / "raw/ucsf-pdgm" / name
    truth = nib.load(folder / f"{name}_tumor_segmentation.nii.gz")
    scans = [read_scan(folder / f"{name}_{s}.nii.gz") for s in ("T1c", "T1", "T2", "FLAIR")]
    return Patient(tumor_type, np.asarray(truth.dataobj), {"As supplied": prepare(scans)})


def load_utsw(tumor_type: str, name: str) -> Patient:
    """Load one UTSW patient, with the FeTS brain alone and with both brains combined."""
    folder = DATA / "raw/utsw-glioma" / name
    truth = nib.load(folder / "rtumorseg_manual_correction.nii.gz")
    fets = [read_scan(folder / f"brain_{s}.nii.gz") for s in ("t1ce", "t1", "t2", "flair")]
    ants = [read_scan(folder / f"brain_{s}_ants.nii.gz") for s in ("t1ce", "t1", "t2", "fl")]
    both = [np.maximum(a, b) for a, b in zip(fets, ants, strict=True)]
    return Patient(
        tumor_type,
        np.asarray(truth.dataobj),
        {"FeTS only": prepare(fets), "Combined": prepare(both)},
    )


def load_model(device: str) -> SegResNet:
    """Load MONAI's pretrained outline model."""
    model = SegResNet(
        blocks_down=[1, 2, 2, 4],
        blocks_up=[1, 1, 1],
        init_filters=16,
        in_channels=4,
        out_channels=3,
        dropout_prob=0.2,
    )
    weights = torch.load(
        DATA / "models/monai-brats-0.5.5/model.pt", map_location="cpu", weights_only=True
    )
    model.load_state_dict(weights.get("model", weights))
    return model.eval().to(device)


def overlap(ours: np.ndarray, theirs: np.ndarray) -> float | None:
    """Return the Dice overlap: 1 is identical, 0 is no overlap, None when both are empty."""
    total = int(ours.sum() + theirs.sum())
    return float(2 * (ours & theirs).sum() / total) if total else None


def score(patient: Patient, version: str, model: SegResNet, device: str) -> Score:
    """Outline one patient and compare it with the hospital's outline."""
    scans = patient.scans[version].to(device)
    output = sliding_window_inference(scans, (240, 240, 160), 1, model, overlap=0.5)
    core, whole, _active = output.sigmoid().cpu().numpy()[0] > 0.5
    true_core = np.isin(patient.truth, [1, 4])
    return Score(
        patient.tumor_type,
        version,
        overlap(whole, patient.truth > 0) or 0.0,
        overlap(core, true_core),
        (core.sum() / 1000, true_core.sum() / 1000),
    )


def report(scores: list[Score]) -> None:
    """Print a Markdown table of the scores for each type."""
    groups: dict[tuple[str, str], list[Score]] = defaultdict(list)
    for item in scores:
        groups[item.version, item.tumor_type].append(item)
        groups[item.version, "All"].append(item)
    print("| Scans | Type | Patients | Whole, median | Mean | Lowest | Under 0.5 "
          "| Core, median | Core ml, model | Core ml, hospital |")  # fmt: skip
    print("|---|---|---|---|---|---|---|---|---|---|")
    for (version, tumor_type), group in groups.items():
        whole = np.array([s.whole for s in group])
        core = np.median([s.core for s in group if s.core is not None])
        model_ml, hospital_ml = np.median([s.core_ml for s in group], axis=0)
        print(f"| {version} | {tumor_type} | {len(group)} | {np.median(whole):.2f} "
              f"| {whole.mean():.2f} | {whole.min():.2f} | {(whole < 0.5).sum()} "
              f"| {core:.2f} | {model_ml:.1f} | {hospital_ml:.1f} |")  # fmt: skip


def main() -> None:
    """Score the sample for one hospital."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hospital", choices=["ucsf", "utsw"])
    hospital = parser.parse_args().hospital
    device = (
        "cuda"
        if torch.cuda.is_available()
        else "mps"
        if torch.backends.mps.is_available()
        else "cpu"
    )
    model = load_model(device)
    load = load_ucsf if hospital == "ucsf" else load_utsw
    chosen = choose(hospital)
    scores = []
    with ThreadPoolExecutor(6) as pool, torch.inference_mode():
        # Small groups, because each loaded patient takes several hundred megabytes.
        for start in range(0, len(chosen), PER_TYPE):
            group = chosen[start : start + PER_TYPE]
            for patient in pool.map(lambda pair: load(*pair), group):
                scores += [score(patient, version, model, device) for version in patient.scans]
    report(scores)


if __name__ == "__main__":
    main()
