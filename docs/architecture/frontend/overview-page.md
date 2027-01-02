# Overview page

The landing page explains BrainSeg to someone with no medical training. It needs no API: everything on it is text, fixed numbers and one sample scan.

## Pages and links

The address after `#` picks the page. `#cases` is Cases; anything else is Overview, so `#data` opens Overview at The data. See `frontend/src/route.ts`.

## Staying honest

The scores are measured, on patients each model hadn't learned from, and say they are not the final test. The website can't run the models yet, so the sample result is labelled as made up. When something changes, update these together:

- `overview/modelScores.ts`: the scores, copied from experiments [004](../../../experiments/004-radiomics-first-model/results.md), [005](../../../experiments/005-two-networks/results.md) and [006](../../../experiments/006-hospital-check/results.md). What we learned from them is in `overview/TheModels.tsx`.
- `overview/HowItWorks.tsx`: which model does each step, and the sample result.
- `overview/stages.ts` and `overview/HeroBrain.tsx`: wording about the outline, which is the dataset's own.

## The sample scan

The page reads one patient from `frontend/public/sample-scan/`. Replacing the files shows another without code changes, but this repository is public, so ask the owner first and update the credit in `scan/SampleCredit.tsx`. Without them the page still works and says the scan couldn't be loaded.

| File | What it holds |
|---|---|
| `t1.jpg`, `t1c.jpg`, `t2.jpg`, `flair.jpg` | One MRI type each, as a sheet of slices from bottom to top |
| `mask.png` | The tumor outline in the same layout. Gray 60 is dead core, 120 swelling, 240 active tumor |
| `scan.json` | `size` of the scan in points (x, y, z; 1 mm each), slice `columns` per sheet, and `tumorCenter` |

The tumor size on screen is counted from the mask: 1,000 points of 1 mm³ make 1 ml.

The current sample is patient 0103 from [UCSF-PDGM](https://doi.org/10.7937/tcia.bdgf-8v37), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cropped, with brightness adjusted. The credit under the picture, and beside the sample patient in Cases, is a condition of that license.

## How the 3D brain works

There is no 3D model of a brain. The slices are stacked into a block of points on the graphics chip. For every pixel on screen, a small program walks a straight line through the block and colors the pixel by the first tissue it meets. This is called ray marching. "See-through" means the line carries on after the brain's surface and also picks up the tumor regions.

- `brain3d/shaders.ts` holds that program, `gpu.ts` the setup, `brainRenderer.ts` the movement, `BrainCanvas.tsx` the dragging and arrow keys.
- It draws only when something changes.
- With reduced motion set on the device, views change at once instead of gliding.
- If the browser has no WebGL 2, or loses it, the hero says so and the steps still explain.
