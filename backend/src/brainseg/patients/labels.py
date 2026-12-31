"""Decide each patient's type label from their gene tests (ADR 0001)."""

from dataclasses import dataclass
from enum import StrEnum


class TumorType(StrEnum):
    """The three types a classifier can name."""

    GLIOBLASTOMA = "Glioblastoma"
    ASTROCYTOMA = "Astrocytoma"
    OLIGODENDROGLIOMA = "Oligodendroglioma"


class Idh(StrEnum):
    """Result of the IDH gene test."""

    WILDTYPE = "wildtype"
    MUTANT = "mutant"
    UNKNOWN = "unknown"


class Codeletion(StrEnum):
    """Whether chromosome arms 1p and 19q are both missing, the mark of oligodendroglioma."""

    INTACT = "intact"
    CODELETED = "co-deleted"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Evidence:
    """What a hospital recorded about one tumor."""

    idh: Idh
    codeletion: Codeletion
    # The type the hospital's diagnosis names, or None when it names something else.
    diagnosis: TumorType | None
    # UCSF names types by today's rules, so its diagnosis must agree. UTSW mixes in older names.
    diagnosis_must_agree: bool


@dataclass(frozen=True)
class Label:
    """The type label we accept, or None, and why."""

    tumor_type: TumorType | None
    reason: str


TABLES_DISAGREE = Label(None, "The hospital's two tables disagree")
DIAGNOSIS_DISAGREES = Label(None, "The diagnosis does not match the genes")

_GLIOBLASTOMA = Label(TumorType.GLIOBLASTOMA, "IDH wildtype, diagnosed as glioblastoma")
_BY_GENES = {
    (Idh.WILDTYPE, Codeletion.INTACT): _GLIOBLASTOMA,
    # Co-deletion separates types only when IDH is mutant, so this test may be missing.
    (Idh.WILDTYPE, Codeletion.UNKNOWN): _GLIOBLASTOMA,
    (Idh.WILDTYPE, Codeletion.CODELETED): Label(None, "IDH wildtype with 1p/19q co-deleted"),
    (Idh.MUTANT, Codeletion.INTACT): Label(
        TumorType.ASTROCYTOMA, "IDH mutant, 1p/19q not co-deleted"
    ),
    (Idh.MUTANT, Codeletion.CODELETED): Label(
        TumorType.OLIGODENDROGLIOMA, "IDH mutant, 1p/19q co-deleted"
    ),
    (Idh.MUTANT, Codeletion.UNKNOWN): Label(None, "IDH mutant, 1p/19q not known"),
}


def label(evidence: Evidence) -> Label:
    """Return the type label the evidence supports."""
    if evidence.idh is Idh.UNKNOWN:
        return Label(None, "IDH not known")
    by_genes = _BY_GENES[evidence.idh, evidence.codeletion]
    if by_genes.tumor_type in {None, evidence.diagnosis}:
        return by_genes
    if by_genes.tumor_type is TumorType.GLIOBLASTOMA:
        return Label(None, "IDH wildtype, not diagnosed as glioblastoma")
    return DIAGNOSIS_DISAGREES if evidence.diagnosis_must_agree else by_genes
