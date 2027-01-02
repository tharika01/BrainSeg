# Overview page

Explains BrainSeg to someone with no medical training, using one sample scan. How it works inside: `docs/architecture/frontend/overview-page.md`.

## Sub-features

- `walkthrough`: four steps, each changing the brain on show and its caption.
- `brain`: a 3D brain that turns by dragging or with the arrow keys.
- `slice`: a "Slice through" slider that cuts the brain open.
- `jump-links`: How it works, The data, The models, What it can't do.
- `tabs`: Overview and Cases.
- `theme`: light and dark, kept after a reload.
- `honesty`: measured scores carry their range, and made-up results are labelled.

## How to get to it

- `http://localhost:5710`, the BrainSeg name, or the Overview tab.
- An address ending in `#how`, `#data`, `#models` or `#limits` opens at that section.

## Driving it

- **Walkthrough.** Click each step button: "Read the scan", "Find the tumor", "See it in 3D", "Identify the type". The step's description appears and the picture changes. Take a screenshot of at least two.
- **Brain.** Drag across it, then press an arrow key with it focused. It turns both times.
- **Slice.** Move "Slice through". The cut through the brain moves with it.
- **Jump links.** Click "The data" under "On this page". The address ends in `#data` and "What the models learned from" sits just below the links.
- **Tabs.** Click Cases. The heading is "Cases". Click Overview to return.
- **Theme.** Click "Switch to dark theme". The page turns dark and the button now reads "Switch to light theme". Reload: it is still dark. Switch back.
- **Honesty.** The scores under The models match the experiments' results, with their ranges, and say they are not the final test. The sample result under How it works says it is made up.
- **Numbers.** Patient counts match the table in `docs/architecture/backend/training-pipeline.md`.
- **Errors.** The browser console has none.

## Gotchas

- Text tools do not list the slice slider. Use a screenshot to find it.
- The picture says "Loading" for a moment. Wait for it before judging.
- A hidden browser pane may not draw the 3D brain. Show the pane first.
- With reduced motion on, views change at once instead of gliding. That is intended.
