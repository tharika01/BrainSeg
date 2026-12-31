# Type labels need tested genes

## Problem

A classifier learns from the type label we give each patient, so a wrong label teaches it a wrong answer. The two hospitals name tumors under different editions of the medical rules: UCSF uses the 2021 names, while UTSW mixes in older ones such as "oligoastrocytoma". Copying their diagnoses would give the same tumor different labels.

## Decision

Set each type label from the IDH and 1p/19q results, with one rule for both hospitals:

| IDH | 1p/19q | Hospital's diagnosis | Type label |
|---|---|---|---|
| Wildtype | Not co-deleted, or not tested | Glioblastoma | Glioblastoma |
| Mutant | Not co-deleted | Any at UTSW; must agree at UCSF | Astrocytoma |
| Mutant | Co-deleted | Any at UTSW; must agree at UCSF | Oligodendroglioma |
| Anything else | | | None |

1p/19q may be missing for a glioblastoma, because co-deletion separates types only when IDH is mutant.

**What we will build:** a script that reads both hospitals' tables and writes one row per patient with the type label, the reason, any flags and the original values. It never changes the hospital files.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Copy each hospital's diagnosis | The names follow different rules. About 40 UTSW patients would get a label their genes contradict. |
| Also label the 17 grade 4 tumors that are IDH-mutant with unknown 1p/19q as astrocytoma | They probably are, and would add about 10% to a rare type, but the label would be inferred rather than tested. |
| Leave out every label with a known weakness | This would lose 47 patients whose evidence is weaker but not contradictory. We flag them instead. |

## How we will verify it

- A unit test for every row of the rule and every reason a patient goes unlabelled.
- A check against the real tables: 732 glioblastomas, 161 astrocytomas, 76 oligodendrogliomas and 151 unlabelled, 1,120 patients in all.
- A check that the hospital files are identical before and after the script runs.
- After training, compare results with and without the flagged glioblastomas, to see whether those labels change the outcome.

## Consequences

- 151 patients cannot train or test a classifier, but can still help train an outline model.
- Astrocytoma and oligodendroglioma stay rare, so training has to allow for that.
