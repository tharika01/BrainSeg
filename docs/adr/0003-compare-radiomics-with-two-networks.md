# Compare radiomics with two image networks

## Problem

We have to name one of three types from few examples: 969 labelled patients, only 76 of them oligodendrogliomas. Large networks can memorize that few patients instead of learning from them. We cannot tell in advance whether fixed measurements or learned patterns will work better.

## Decision

Train both kinds of model on the same patients and folds, and compare them by balanced accuracy.

- **Radiomics:** measurements of the whole tumor's shape, brightness and texture, given to logistic regression. Boosted trees replace it only if clearly better.
- **Networks:** 3D ResNet-18 and DenseNet-121, trained from scratch with the same data, settings and number of attempts. We keep the better one.

Each network sees a 144 mm cube centered on the tumor, at 1.5 mm per voxel, holding the four scans and the outline. In training, mistakes on rare types cost more in proportion to their rarity, and scans are varied with mirror flips, small turns and small brightness changes.

**What we will build:** a radiomics step, a cube-cutting step, and one training program that runs either network through all five folds.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Networks only | Nothing would show whether they beat a simpler model that is easier to explain. |
| Radiomics only | It can use only the measurements we chose, and may miss other patterns. |
| Flat 2D slices | They give more examples, but lose the tumor's shape between slices, and slices from one patient are not independent examples. |
| The whole head | Most of it is healthy brain, and it offers more hospital-specific clues to learn by mistake. |
| A 144 mm cube at full 1 mm detail | About 3.4 times as many voxels to process. Worth trying if fine detail proves to matter. |
| Start from a network pretrained on other medical scans | It may help, but would make the comparison unequal unless both networks had one. A later experiment. |
| Repeat rare patients instead of raising their cost | It shows the same few patients more often, which encourages memorizing them. |

## How we will verify it

- Unit tests that the cube is centered on the tumor, keeps its real-world size at the edge of a scan, and keeps scans and outline aligned.
- A test that radiomics gives known answers for simple shapes, such as the volume of a ball.
- A test that no patient is in both the training and checking part of a fold, and that anything learned from data comes only from the training part.
- A quick check that each network can memorize a handful of patients. One that cannot has a bug.
- Scores for each type and hospital across the five folds, with their spread, compared with always answering glioblastoma (33% balanced accuracy).

## Consequences

- Five folds take about 10 hours per network on the M4 Max, estimated from a short speed test that left out loading time.
- About 1.4% of tumors are longer than the cube and lose a little at the edges.
- PyRadiomics' latest release has no ready-made build for Python 3.12. We expect to pin a newer version from its repository, which is not tested yet.
