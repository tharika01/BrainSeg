# How we test Cases

Three kinds of check, because each finds mistakes the others miss. **Cases, scans, starting an analysis, finding the tumor, seeing it in 3D and rerunning are tested this way.** The rest of the analysis has its design model, and its code comes next.

| Check | The question it answers | Tool |
|---|---|---|
| Design models | Can the steps happen in an order that breaks our rules? | TLA+ |
| Scenarios | Does the running API do what we promised? | pytest-bdd |
| Ordinary tests | Is every small detail right? | pytest and Vitest |

## Design models, before the code

TLA+ is a language for describing the states a system can be in, the steps that change them, and the rules that must always hold. Its checker, TLC, tries every order of those steps within a small setup, such as two cases and two workers. If a rule can break, it shows the exact steps that break it.

There is one model for each ADR. [Design models](../design-models/README.md) shows how to run and read them, and what they found.

| Model | Steps it mixes | Rules that must always hold |
|---|---|---|
| Cases | Create, rename, delete and start, from two tabs | An owner never has two blank cases. A case is never deleted while it is being analyzed |
| Scans | Upload, replace, remove, a lost connection, start and delete | A slot never points at a missing file. Scans never change once an analysis has started |
| Analysis | Start, cancel, rerun, change scans, delete, and workers that finish, crash or sleep | A cancelled case never becomes done by itself. Two workers never save the same step. Every analysis ends |

- **A model checks the design, not our code.** Every mistake it finds also becomes a scenario or an ordinary test.
- **See it fail first.** We remove a protection, such as the lock, and confirm that TLC finds the mistake. Then we put it back.
- **It runs with its own command**, `make check-design`, whenever a design or its model changes. It needs Java, so it isn't part of `make check`.

## Scenarios, in plain English

Scenarios are written in Gherkin, the format Cucumber made popular. Anyone can read them:

```gherkin
Scenario: A case can't be deleted while it is being analyzed
  Given a case that is being analyzed
  When I delete it
  Then I am told "This case is being analyzed. Cancel the analysis first, then delete it."
  And the case is still there
```

- There is one set each for cases, scans and analysis. Every user flow in the ADRs has at least one scenario.
- They call the real API, with a real Postgres and a temporary file store. Scans are made up, never a patient's.
- Scenarios about a worker run the real worker code with a stand-in model that answers at once. "The outline worker does its next job" is one turn of its loop, and the type worker's scenarios say the same.
- Scenarios about a crash start a real worker as a program of its own and kill it at a chosen moment. Its loans last 2 seconds instead of a minute, so the next worker can soon take over.
- "At the same moment" means two requests that really overlap. One is held just before it saves, while Postgres makes the other wait.
- pytest-bdd runs them inside pytest, so `make check` and GitHub include them.

## Ordinary tests, for the details

Limits, damaged files and exact values stay as ordinary tests, such as a name of 80 characters against one of 81. In Gherkin they would be long and hard to read. Website pages keep their Vitest tests, with replies faked at the network.

Once the screens exist, a few scenarios will also run in a real browser.

## Where the tests are

Both folders in `backend/tests/` copy the layout of the code, so a file's tests are easy to find.

| Folder | What belongs there |
|---|---|
| `unit/` | One piece of logic by itself. No Postgres and no running API |
| `integration/` | Parts working together: the API, Postgres, the file store, MLflow, or training from start to finish. Scenarios sit beside the tests that run them |
| `helpers/` | Made-up scans, patients and cases that both use |

To run only the quick ones while you work: `cd backend && uv run pytest tests/unit`. `make check` always runs everything.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Cucumber itself | It has no version for Python. pytest-bdd reads the same format and shares our test setup. |
| behave | A good Gherkin tool, but it has its own runner, so we would keep two test setups. |
| Every test in Gherkin | Each step needs code behind it. For small details that is extra work and no clearer. |
| Only TLA+ | It never runs our code, so it can't find a mistake in it. |
| Only tests | They try the orders we thought of. Timing mistakes hide in the ones we didn't. |
