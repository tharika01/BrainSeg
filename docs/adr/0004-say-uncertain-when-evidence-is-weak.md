# Say "Uncertain" when the evidence is weak

## Problem

A classifier always picks a type, even when it is close to guessing, and a wrong type stated with confidence is worse than no answer. A model's own confidence is often too high, so it cannot be trusted as it comes.

## Decision

Name a type only when radiomics and the better network agree and both are confident enough. Otherwise the result is "Uncertain".

We set "confident enough" from the development set. In five-fold cross-validation every patient is held back once, so each gets an answer from a model that never trained on them. Comparing those answers with the type labels lets us:

1. **Adjust each model's confidence**, so that answers given with 80% confidence are right about 80% of the time.
2. **Choose the cutoff**: the lowest confidence at which named answers are right at least 90% of the time for each type.

The network's answer is the average of its five copies, one from each fold.

**A very small tumor is also "Uncertain".** The models can sound sure about a tumor unlike any they learned from. So an outline smaller than the smallest tumor among the patients they learned from gives "Uncertain", whatever the models say. Today that limit is 8.3 ml. Each release holds its own, measured on the development set.

"Uncertain" always gives its reason: the models disagree, they aren't sure enough, or the tumor is too small.

**What we will build:** a step that fits the adjustment and cutoff from the held-back answers, and the rule that turns two model answers into one result.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Always name a type | It hides weak evidence from the reader. |
| Use the model's confidence unadjusted | It is often too high, so a cutoff on it would promise more than it delivers. |
| Pick a round number such as 80% | Nothing would connect it to how often the answers are right. |
| Name a type at any size | No patient we learned from had a tumor that small, so nothing shows whether the answer can be trusted. |
| Use one model only | Two different kinds of model agreeing is stronger evidence than one being sure. |
| Choose the cutoff on the final test set | The final test would no longer be an independent check. |
| Retrain one network on the whole development set | No patients would be left to show when to stop training or how far to trust it. |

## How we will verify it

- Unit tests for each path to a result: agreement above the cutoff, agreement below it, disagreement, an outline under the size limit, and an empty outline.
- A test that the adjustment, cutoff and size limit come from the development set only, never the final test set.
- A chart of stated confidence against how often answers were right, before and after adjustment.
- On the final test set: how often named answers are right for each type, and how often the result is "Uncertain".

## Consequences

- Held-back patients also help choose the better network, so their scores are slightly flattering. The final test set shows whether the 90% holds.
- The confidence is adjusted on single copies but used on their average, which may behave a little differently. The final test set covers this too.
- A real but very small tumor never gets a type. Its outline and size are still shown.
- About 60 oligodendrogliomas may be too few to reach 90%. If so, we say so rather than lower the target quietly.
- A model that is much weaker than the other would make "Uncertain" common. We watch how often that happens.
