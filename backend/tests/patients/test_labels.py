import pytest

from brainseg.patients.labels import Codeletion, Evidence, Idh, TumorType, label

GBM, ASTRO, OLIGO = TumorType
WILD, MUTANT, NO_IDH = Idh
INTACT, CODELETED, NO_CODELETION = Codeletion


@pytest.mark.parametrize(
    ("idh", "codeletion", "diagnosis", "expected"),
    [
        (WILD, INTACT, GBM, GBM),
        (WILD, NO_CODELETION, GBM, GBM),
        (MUTANT, INTACT, ASTRO, ASTRO),
        (MUTANT, CODELETED, OLIGO, OLIGO),
    ],
)
@pytest.mark.parametrize("must_agree", [True, False])
def test_tested_genes_give_a_type(
    *, idh: Idh, codeletion: Codeletion, diagnosis: TumorType, expected: TumorType, must_agree: bool
) -> None:
    assert label(Evidence(idh, codeletion, diagnosis, must_agree)).tumor_type is expected


@pytest.mark.parametrize(
    ("evidence", "reason"),
    [
        (Evidence(NO_IDH, INTACT, GBM, diagnosis_must_agree=False), "IDH not known"),
        (
            Evidence(MUTANT, NO_CODELETION, ASTRO, diagnosis_must_agree=True),
            "IDH mutant, 1p/19q not known",
        ),
        (
            Evidence(WILD, INTACT, None, diagnosis_must_agree=False),
            "IDH wildtype, not diagnosed as glioblastoma",
        ),
        (
            Evidence(WILD, CODELETED, GBM, diagnosis_must_agree=False),
            "IDH wildtype with 1p/19q co-deleted",
        ),
        (
            Evidence(MUTANT, CODELETED, ASTRO, diagnosis_must_agree=True),
            "The diagnosis does not match the genes",
        ),
    ],
)
def test_unsettled_evidence_gives_no_type(evidence: Evidence, reason: str) -> None:
    result = label(evidence)

    assert result.tumor_type is None
    assert result.reason == reason


def test_older_diagnosis_names_do_not_override_genes_at_utsw() -> None:
    evidence = Evidence(MUTANT, INTACT, GBM, diagnosis_must_agree=False)

    assert label(evidence).tumor_type is ASTRO
