# Analysis

Starting an analysis of four scans, watching it, and finding the tumor. The rules are in `docs/adr/0008-analyze-a-case.md`.

## Sub-features

- `start`: queue an analysis, once, however often Start is pressed.
- `watch`: the page follows the four steps by itself.
- `find`: the outline worker checks the scans, finds the tumor and saves an outline, or says there was none.

## How to get to it

- A case with four good scans. The quickest is New case, then Use the sample patient.
- Models in use. With none, Start is refused. For made-up ones, run `export BRAINSEG_STAND_IN=1`, then `make stand-in-release` and `make dev` in the same terminal.

## Driving it

- **No models.** With the `release_in_use` table empty, press Start analysis. A note above the rows says no models are in use. The case is still a draft, and Start can be pressed again.
- **Start.** Press it. The button says "Starting…", then the page says "Waiting to start" above four waiting steps. With made-up models it also says "Made-up values." Rename and Delete are gone. Tab and Enter work too, and the focus moves to the heading.
- **Another tab.** Open a ready case in two tabs. Remove T2 in one and press Start in the other: it says to add all four, and the T2 row is empty. Start in one tab, then replace a scan in the other: it is refused.
- **Questions.** In the network tools, the case is asked for every 5 seconds. With the worker stopped, move a step by hand: `update analysis_steps set status = 'running' where step = 'check_scans'`. The heading changes, and the questions come every 2 seconds. Hide the tab: they stop, and one goes out as you return.
- **Find the tumor.** With the worker running, press Start. Within seconds Check scans says "All four line up" and Find tumor says "42 ml outlined". The case folder in `data/files/saved/cases/` has one more folder, with `outline.nii.gz`. Its `analyses` row has that folder's name and the size.
- **Nothing outlined.** Made-up models always find something. Run the worker with a model that returns an empty outline (`no_tumor` in `backend/tests/helpers/working.py`). The page says "No tumor region detected", and that a tumor can still be missed.
- **A scan that can't be used.** Stop the worker, start a case, delete its T2 file, then start the worker. Check scans says "Failed" and the other steps "Not run". The log names T2, and no case or file.
- **Stopping.** Press Ctrl-C once in the `make dev` terminal. The API, the website and the worker all stop.
- **The real outline model.** Until a real release exists, give the worker's code `brainseg/outlines/model.py` by hand. Compare the outline of one development patient with the saved one: they should be the same.
- **Lost connection.** Stop the API. The steps stay, under a note that says we're reconnecting. Start the API: the note goes within 5 seconds.
- **Deleted elsewhere.** Set the case to `cancelled` in the database and delete it from the list in another tab. The page says it may have been deleted.

## Gotchas

- No worker identifies the type yet, so a case with an outline stays at Identify type. It can't be deleted until its status is changed in the database.
- The API and the worker read `BRAINSEG_STAND_IN` when they start. Without it, release 0 counts as no release at all.
