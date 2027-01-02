# Analysis

Starting an analysis of four scans and watching it. The rules are in `docs/adr/0008-analyze-a-case.md`.

## Sub-features

- `start`: queue an analysis, once, however often Start is pressed.
- `watch`: the page follows the four steps by itself.

## How to get to it

- A case with four good scans. The quickest is New case, then Use the sample patient.
- Models in use. With none, Start is refused. For made-up ones, run `export BRAINSEG_STAND_IN=1`, then `make stand-in-release` and `make dev` in the same terminal.

## Driving it

- **No models.** With the `release_in_use` table empty, press Start analysis. A note above the rows says no models are in use. The case is still a draft, and Start can be pressed again.
- **Start.** Press it. The button says "Starting…", then the page says "Waiting to start" above four waiting steps. With made-up models it also says "Made-up values." Rename and Delete are gone. Tab and Enter work too, and the focus moves to the heading.
- **Another tab.** Open a ready case in two tabs. Remove T2 in one and press Start in the other: it says to add all four, and the T2 row is empty. Start in one tab, then replace a scan in the other: it is refused.
- **Questions.** In the network tools, the case is asked for every 5 seconds. No worker exists yet, so move a step by hand: `update analysis_steps set status = 'running' where step = 'check_scans'`. The heading changes, and the questions come every 2 seconds. Hide the tab: they stop, and one goes out as you return.
- **Lost connection.** Stop the API. The steps stay, under a note that says we're reconnecting. Start the API: the note goes within 5 seconds.
- **Deleted elsewhere.** Set the case to `cancelled` in the database and delete it from the list in another tab. The page says it may have been deleted.

## Gotchas

- Nothing runs the analysis yet, so a started case stays at "Waiting to start". It can't be deleted until its status is changed in the database.
- The API reads `BRAINSEG_STAND_IN` when it starts. Without it, release 0 counts as no release at all.
