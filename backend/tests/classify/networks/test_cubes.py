from pathlib import Path

import numpy as np

from brainseg.classify.networks.cubes import CUBE_POINTS, crop, cut_cube, read_cubes, tumor_center
from brainseg.patients.labels import TumorType
from tests.classify.helpers import patient

SIZE = (200, 200, 155)


def outline_box(start: tuple[int, int, int], length: int) -> np.ndarray:
    outline = np.zeros(SIZE, dtype=bool)
    outline[tuple(slice(place, place + length) for place in start)] = True
    return outline


def test_the_cube_is_centered_on_the_largest_piece() -> None:
    outline = outline_box((60, 80, 40), 30)
    outline[5, 5, 5] = True

    assert tumor_center(outline) == [75, 95, 55]


def test_a_cube_past_the_edge_keeps_its_size_and_is_filled_with_background() -> None:
    volumes = np.ones((1, *SIZE), dtype=np.float32)

    cube = crop(volumes, [0, 100, 75], size=20)

    assert cube.shape == (1, 20, 20, 20)
    assert not cube[0, :10].any()
    assert cube[0, 10:].all()


def test_scans_and_outline_stay_aligned_and_keep_their_real_size() -> None:
    outline = outline_box((20, 80, 40), 30)
    volumes = np.random.default_rng(0).normal(100, 1, (4, *SIZE)).astype(np.float32)
    volumes[:, outline] += 100

    cube = cut_cube(volumes, outline)

    assert cube.shape == (5, CUBE_POINTS, CUBE_POINTS, CUBE_POINTS)
    drawn = cube[4] > 0.5
    # 30 mm is 20 points of 1.5 mm.
    assert drawn.sum() == 20**3
    assert drawn[38:58, 38:58, 38:58].all()
    for scan in cube[:4]:
        assert scan[drawn].min() > scan[cube[4] == 0].max()


def test_patients_without_a_cube_are_left_out(tmp_path: Path) -> None:
    patients = [patient(i, TumorType.GLIOBLASTOMA) for i in range(3)]
    for number in (0, 2):
        np.save(tmp_path / f"P{number}.npy", np.full((5, 2, 2, 2), number, dtype=np.float16))

    found, cubes = read_cubes(patients, tmp_path)

    assert [p.patient_id for p in found] == ["P0", "P2"]
    assert cubes[:, 0, 0, 0, 0].tolist() == [0, 2]
