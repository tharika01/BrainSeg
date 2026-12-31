# 002: Which UTSW skull-removal version should we use?

| | |
|---|---|
| Date | 2026-12-31 |
| Status | Finished |
| MLflow runs | None. Nothing was trained |

## Question

UTSW supplies each scan twice, with the skull removed by two different tools, FeTS and ANTs. How much tumor does each tool cut away by mistake?

## Why

While checking the download, we found hand-corrected outlines that reached outside the brain in 50 patients. A model cannot learn from tumor that has been cut out, and nothing would show an error.

## What we expect

No prediction was written before the first run. We had planned to use the FeTS version.

## What we do

- **Patients:** all 625 to check that the two versions agree, and the 362 with a hand-corrected outline to measure lost tumor.
- **Method:** count the share of each outline that falls outside the brain in the FeTS version, in the ANTs version, and when a point is kept if either tool kept it.

Nothing was trained or tuned, so it does not matter which patients later join the final test set.

## Run it

About one minute. It needs the UTSW dataset in `data/`.

```bash
uv run --script experiments/002-utsw-skull-removal/run.py
```
