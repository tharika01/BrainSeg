from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when

from brainseg.database.connection import Database
from brainseg.file_store.places import OUTLINE
from brainseg.file_store.store import FileStore
from brainseg.releases.decision import Confidences
from brainseg.releases.models import TypeModels
from brainseg.scan_files.hospital_scans import Outline, Volume
from brainseg.scan_files.nifti import save_image
from tests.helpers.cases import Story
from tests.helpers.made_up_scans import AFFINE, FULL_SIZE
from tests.helpers.working import answering, outline_worker, sure, type_models, type_worker

scenarios("identify_type.feature")


@dataclass
class Given:
    """The stand-ins this scenario's worker is given, and which releases it asked for."""

    models: TypeModels
    releases: list[int] = field(default_factory=list)

    def load(self, release: int) -> TypeModels:
        self.releases.append(release)
        return self.models


@pytest.fixture
def stand_in() -> Given:
    return Given(type_models(sure("glioblastoma"), sure("glioblastoma")))


@given("a 6 ml outline was found")
def outline_found(db: Database, files: FileStore) -> None:
    assert outline_worker(db, files).do_next()


@given(parsers.parse("Radiomics is {percent:d}% sure of {kind}"))
def radiomics_says(stand_in: Given, percent: int, kind: str) -> None:
    stand_in.models = replace(stand_in.models, radiomics=answering(sure(kind, percent / 100)))


@given(parsers.parse("DenseNet-121 is {percent:d}% sure of {kind}"))
def densenet_says(stand_in: Given, percent: int, kind: str) -> None:
    stand_in.models = replace(stand_in.models, densenet=answering(sure(kind, percent / 100)))


@given(parsers.parse("the release's size limit is {limit:f} ml"))
def size_limit(stand_in: Given, limit: float) -> None:
    rule = replace(stand_in.models.rule, size_limit_ml=limit)
    stand_in.models = replace(stand_in.models, rule=rule)


@given(parsers.re(r"Radiomics fails (?P<times>\d+) times?"))
def radiomics_fails(stand_in: Given, times: str) -> None:
    left = [RuntimeError()] * int(times)
    works = stand_in.models.radiomics

    def fail_first(volumes: Volume, outline: Outline) -> Confidences:
        if left:
            raise left.pop()
        return works(volumes, outline)

    stand_in.models = replace(stand_in.models, radiomics=fail_first)


def the_file(files: FileStore, file: str) -> Path:
    [found] = files.saved.rglob(OUTLINE if file == "outline" else "*_t2.nii.gz")
    return found


@given(parsers.parse("the {file} is missing"))
def file_missing(files: FileStore, file: str) -> None:
    the_file(files, file).unlink()


@given(parsers.parse("the {file} is cut off"))
def file_cut_off(files: FileStore, file: str) -> None:
    path = the_file(files, file)
    path.write_bytes(path.read_bytes()[:-100])


@given(parsers.parse("the {file} is replaced by another one"))
def file_replaced(files: FileStore, file: str) -> None:
    other = np.zeros(FULL_SIZE, dtype=np.uint8)
    other[100:110, 100:110, 70:80] = 1
    save_image(other, AFFINE, the_file(files, file))


@when("the type worker does its next job")
def next_job(db: Database, files: FileStore, stand_in: Given) -> None:
    worker = type_worker(db, files, stand_in.models)
    worker.load_models = stand_in.load
    assert worker.do_next()


@when("the type worker does every job it can")
def every_job(db: Database, files: FileStore, stand_in: Given) -> None:
    worker = type_worker(db, files, stand_in.models)
    while worker.do_next():
        pass


@when("the type worker does its next job and I look at the case meanwhile")
def look_meanwhile(
    api: TestClient, db: Database, files: FileStore, story: Story, stand_in: Given
) -> None:
    def look() -> None:
        story.replies.append(api.get(f"/api/cases/{story.case_id}"))

    models = replace(stand_in.models, densenet=answering(sure("glioblastoma"), look))
    assert type_worker(db, files, models).do_next()


@then(parsers.re(r"the result is (?P<kind>\w+), (?P<percent>\d+)% confident"))
def names_a_type(story: Story, kind: str, percent: str) -> None:
    case = story.reply.json()
    analysis = case["analysis"]
    assert (case["status"], analysis["result"]) == ("done", kind)
    # The lower of the two models' confidence.
    assert analysis["confidence"] == int(percent) / 100
    assert analysis["uncertain_because"] is None
    assert [answer["model"] for answer in analysis["model_answers"]] == ["radiomics", "densenet"]
    assert [answer[kind] for answer in analysis["model_answers"]] == [0.9, 0.8]
    assert (analysis["release"], analysis["volume_ml"]) == (3, 6)
    assert analysis["finished_at"]


@then(parsers.parse("the result is uncertain, because of {reason}"))
def is_uncertain(story: Story, reason: str) -> None:
    case = story.reply.json()
    analysis = case["analysis"]
    assert (case["status"], analysis["result"]) == ("done", "uncertain")
    assert (analysis["uncertain_because"], analysis["confidence"]) == (reason, None)
    assert len(analysis["model_answers"]) == 2


@then(parsers.parse('the explanation is "{words}"'))
def explanation_is(story: Story, words: str) -> None:
    assert story.reply.json()["analysis"]["explanation"] == words


@then(parsers.parse("the page can say the outline is {size:d} ml and the limit {limit:f} ml"))
def size_and_limit(story: Story, size: int, limit: float) -> None:
    analysis = story.reply.json()["analysis"]
    assert (analysis["volume_ml"], analysis["size_limit_ml"]) == (size, limit)


@then(parsers.parse("the list shows {result}"))
def list_shows(api: TestClient, result: str) -> None:
    [row] = api.get("/api/cases").json()["cases"]
    assert (row["status"], row["result"]) == ("done", result)


@then("no model's answer is shown yet")
def no_answer_yet(story: Story) -> None:
    analysis = story.reply.json()["analysis"]
    assert (analysis["model_answers"], analysis["result"]) == (None, None)


@then(parsers.parse("release {release:d} was used and is named"))
def release_used(story: Story, stand_in: Given, release: int) -> None:
    assert stand_in.releases == [release]
    assert story.reply.json()["analysis"]["release"] == release
