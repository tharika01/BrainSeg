"""Find a saved run again in MLflow."""

from pathlib import Path

import pytest

from brainseg.classify.scoring.tracking import latest_run, tracked_run


def test_the_newest_finished_run_is_found_and_failed_ones_are_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("brainseg.classify.scoring.tracking.table_version", lambda: "v1")
    with tracked_run("e", "model", {}, tmp_path):
        pass
    with tracked_run("e", "model", {}, tmp_path) as newest:
        pass
    with pytest.raises(RuntimeError), tracked_run("e", "model", {}, tmp_path):
        raise RuntimeError

    assert latest_run("e", "model", tmp_path) == newest
    with pytest.raises(LookupError):
        latest_run("e", "other", tmp_path)
