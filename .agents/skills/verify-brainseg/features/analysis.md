# Analysis

Starting an analysis of four scans, watching it, finding the tumor, identifying its type and explaining the result. The rules are in `docs/adr/0008-analyze-a-case.md`.

## Sub-features

- `start`: queue an analysis, once, however often Start is pressed.
- `watch`: the page follows the four steps by itself.
- `find`: the outline worker checks the scans, finds the tumor and saves an outline, or says there was none.
- `identify`: the type worker asks two models, then names a type or says "Uncertain" and why.

## How to get to it

- A case with four good scans. The quickest is New case, then Use the sample patient.
- Models in use. With none, Start is refused. For made-up ones, run `export BRAINSEG_STAND_IN=1`, then `make stand-in-release` and `make dev` in the same terminal.

## Driving it

- **No models.** With the `release_in_use` table empty, press Start analysis. A note above the rows says no models are in use. The case is still a draft, and Start can be pressed again.
- **Start.** Press it. The button says "Starting…", then the page says "Waiting to start" above four waiting steps. With made-up models it also says "Made-up values." Rename and Delete are gone. Tab and Enter work too, and the focus moves to the heading.
- **Another tab.** Open a ready case in two tabs. Remove T2 in one and press Start in the other: it says to add all four, and the T2 row is empty. Start in one tab, then replace a scan in the other: it is refused.
- **Questions.** In the network tools, the case is asked for every 5 seconds. With the worker stopped, move a step by hand: `update analysis_steps set status = 'running' where step = 'check_scans'`. The heading changes, and the questions come every 2 seconds. Hide the tab: they stop, and one goes out as you return.
- **Find the tumor.** With the worker running, press Start. Within seconds Check scans says "All four line up" and Find tumor says "42 ml outlined". The case folder in `data/files/saved/cases/` has one more folder, with `outline.nii.gz`. Its `analyses` row has that folder's name and the size.
- **Every kind of result.** Made-up models answer by which scans are brightest, and the same way every time. Use the sample patient as it is for a glioblastoma (82% confident). For the others, create a case and add the sample's own files from `data/raw/ucsf-pdgm/UCSF-PDGM-0103/` in these slots:

  | T1 with contrast | T1 | T2 | FLAIR | Result |
  |---|---|---|---|---|
  | `T1` | `T1c` | `T2` | `FLAIR` | Astrocytoma, 79% |
  | `T2` | `T1` | `T1c` | `FLAIR` | Oligodendroglioma, 78% |
  | `T1c` | `FLAIR` | `T2` | `T1` | Uncertain: the models disagree |
  | `T1c` | `T1` | `FLAIR` | `T2` | Uncertain: not sure enough |
  | `FLAIR` | `T1` | `T2` | `T1c` | Uncertain: too small, about 5 ml |
  | `T1` | `FLAIR` | `T2` | `T1c` | No tumor region detected |

  The same result shows on the Cases list. Only the sample button adds the "Sample patient" label: files added by hand don't have it.
- **Open the steps.** On a finished case, Tab to each step and press Enter or Space. Several stay open at once. Identify type shows both models' confidence in all three types, and the overall confidence is the lower of the two for the named type. A tumor too small to name shows the limit instead.
- **Nothing outlined.** Use the last row above. The page says "No tumor region detected", and that a tumor can still be missed.
- **A scan that can't be used.** Stop the worker, start a case, delete its T2 file, then start the worker. Check scans says "Failed" and the other steps "Not run". The log names T2, and no case or file.
- **An outline that can't be used.** Stop the type worker, start a case, wait for the outline, delete its `outline.nii.gz`, then start the worker. Identify type says "Failed", and the log says the outline is missing.
- **Stopping.** Press Ctrl-C once in the `make dev` terminal. The API, the website and both workers all stop.
- **The real outline model.** Until a real release exists, give the worker's code `brainseg/outlines/model.py` by hand. Compare the outline of one development patient with the saved one: they should be the same.
- **Lost connection.** Stop the API. The steps stay, under a note that says we're reconnecting. Start the API: the note goes within 5 seconds.
- **Deleted elsewhere.** Set the case to `cancelled` in the database and delete it from the list in another tab. The page says it may have been deleted.

## Gotchas

- The API and the workers read `BRAINSEG_STAND_IN` when they start. Without it, release 0 counts as no release at all.
