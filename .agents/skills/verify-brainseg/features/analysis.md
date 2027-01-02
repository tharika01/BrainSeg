# Analysis

Starting an analysis of four scans, watching it, finding the tumor, identifying its type, explaining the result, cancelling, rerunning, opening a previous analysis, and changing the scans after a failure. The rules are in `docs/adr/0008-analyze-a-case.md`.

## Sub-features

- `start`: queue an analysis, once, however often Start is pressed.
- `watch`: the page follows the four steps by itself.
- `find`: the outline worker checks the scans, finds the tumor and saves an outline, or says there was none.
- `identify`: the type worker asks two models, then names a type or says "Uncertain" and why.
- `cancel`: stop an analysis, and keep the steps that finished.
- `rerun`: analyze the same scans again, when that can give something new.
- `previous`: open an earlier result, with its own steps and outline.
- `recover`: another worker carries on after a crash, and the page says when none is there.
- `change`: make a failed or cancelled case a draft again, to replace a scan.
- `see`: the scan in 3D beside the steps, with the outline over it.

## How to get to it

- A case with four good scans. The quickest is New case, then Use the sample patient.
- Models in use. With none, Start is refused. Run `export BRAINSEG_STAND_IN=1`, then `make trial-release` (real outline, made-up type) or `make stand-in-release` (everything made up), and `make dev` in the same terminal. What follows uses the made-up ones unless it says otherwise.

## Driving it

- **No models.** With the `release_in_use` table empty, press Start analysis. A note above the rows says no models are in use. The case is still a draft, and Start can be pressed again.
- **Start.** Press it. The button says "Starting…", then the page says "Waiting to start" above four waiting steps. With made-up models it also says "Made-up values." Cancel analysis takes the place of Rename and Delete. Tab and Enter work too, and the focus moves to the heading.
- **Another tab.** Open a ready case in two tabs. Remove T2 in one and press Start in the other: it says to add all four, and the T2 row is empty. Start in one tab, then replace a scan in the other: it is refused.
- **Questions.** In the network tools, the case is asked for every second. With the worker stopped, move a step by hand: `update analysis_steps set status = 'running' where step = 'check_scans'`. The heading changes, and the questions come twice a second. Hide the tab: they stop, and one goes out as you return.
- **Every step in turn.** With both workers running, press Start and watch: Checking your scans, Looking for a tumor, We found an area (the outline appears), Almost done, then the result. Each stays for about 0.7 seconds, and the running step has a turning ring. Reload the finished case: it opens at the result.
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
- **See it in 3D.** T1 with contrast shows while Find tumor runs, and the outline appears by itself. Press each small picture: it becomes the large one, and the slider cuts in its direction. Press Full screen: the pictures fill the window and stay sharp, and Escape ends it. Move the slice, turn the large 3D view by dragging and with the arrow keys, fade and hide the outline: the network tools show no new request. FLAIR asks for one file, and going back asks for none. Take a screenshot: text tools can't see a drawing.
- **Left and right.** Upload the heads from `marked_on_the_left` in `backend/tests/helpers/made_up_scans.py`, stop the type worker, and run the outline worker with `brightest_points` from `working.py`. From above, the outline covers the mark on your right. Set `isRadiologicalConvention` to false in `headView.ts`: it moves to your left. Put it back.
- **The outline won't load.** Move `outline.nii.gz` out of the case's folder and reload. The scan and steps stay, with "We couldn't load the outline." Put the file back and press Try again.
- **No 3D.** Start Chrome with `--disable-3d-apis`. The page says this browser can't show the scan, and the steps still work.
- **The real outline model.** Run `make trial-release` and analyze the sample patient. Find tumor says "116 ml outlined", and the outline covers the bright area on FLAIR. The saved `outline.nii.gz` is the same as the sample's file in `data/derived/outlines/`. The page says that the outline is real and the type made up. Move `model.pt` away and restart the worker: its log says the file is missing, and it takes no jobs.
- **Lost connection.** Stop the API. The steps stay, under a note that says we're reconnecting. Start the API: the note goes within 5 seconds.
- **No worker.** Start a case, then run `kill -9` on the worker it needs: `pgrep -fl outline_worker` or `type_worker` gives its number. After a minute the page says "The analysis service isn't responding", and the steps stay. Start that worker again with `make outline-worker` or `make type-worker`: within seconds the message goes, and the analysis carries on. To catch a model while it runs, make it slow as described below.
- **A slow step, and a long queue.** Make the model take over a minute, and start two cases. The first says "Looking for a tumor" and the second "Waiting to start" throughout. Neither shows the message.
- **A release that won't load.** Start a case with made-up models, and the worker without `BRAINSEG_STAND_IN`. Its log says why, once. After a minute the page shows the message.
- **Cancel while it waits.** With the worker stopped, start a case and press Cancel analysis. The focus is on Keep going, and that button and Escape change nothing. Cancel it: all four steps say "Cancelled", the focus is on the heading, and `jobs` is empty.
- **Cancel while the model runs.** Make the model slow, with a `time.sleep` around it in a script of your own. Cancel during Find tumor. The page changes at once. When the model ends, the worker's log says "A result came too late and was not saved", and no `outline.nii.gz` is left.
- **Cancel after the outline.** Stop the type worker, start a case and wait for the outline. Then cancel it. The page says you can still see the outline, and that there is no tumor type.
- **Too late.** With the slow model that finds nothing, leave the question open until it ends. The question closes, and a note says the analysis finished before it could be cancelled.
- **Cancel with the API stopped.** The question stays open and says BrainSeg can't be reached. Start the API and press again: it is cancelled.
- **Deleted elsewhere.** Cancel the case in another tab, then delete it there. The page says it may have been deleted.
- **Change scans.** Stop the type worker, start a case, wait for the outline, then cancel it. Press Change scans: the case is a draft with its four scans, the focus is on them, and a note says to replace the wrong one. The outline's folder is gone from `data/files/saved/cases/`. Replace T2: its old folder goes too. The Cases list says "Draft". Start again: the new analysis runs, and the `analyses` table still has the first.
- **Change scans in two tabs.** Open a cancelled case in both. Start it again from one and press Change scans in the other: a note says to cancel first, and the running analysis shows. A case with a result never offers the button, even when a rerun fails.
- **Rerun after a failure or a cancel.** Press Rerun analysis, also with Enter. The page says "Waiting to start", and the focus is on the heading. No earlier result means no "View previous analysis".
- **Rerun with other models.** Until real releases exist, this needs a database of your own. Set the number in `release_in_use` by hand, and run the workers from a script where `_check_known` in `releases/models.py` accepts it. A finished case then says different models are in use. With the same number it offers no Rerun, and the request gets `409`.
- **A previous analysis.** During and after that rerun, open View previous analysis at the bottom. The note names its release, and the steps and outline are its own, while the status at the top follows the rerun. Reload: it is still there. Show newest goes back. Take a screenshot just after pressing Rerun: the old outline must be gone.
- **Rerun elsewhere.** With a finished case open, rerun it in another tab, then come back. The page shows the rerun.

## Gotchas

- The API and the workers read `BRAINSEG_STAND_IN` when they start. Without it, the trial and made-up models count as no release at all.
