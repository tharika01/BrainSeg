# BrainSeg

Brain MRI in; tumor outline, tumor type and a plain-language explanation out. A student project held to production standards, whose owner is learning computer vision along the way: explain ML choices in plain words.

`make check` is the gate: work is done when it passes. GitHub runs the same checks on every pull request to `main`. `make format` fixes what can be fixed automatically. `make dev` runs the API and website together.

## Where to look

- [.agents/skills/scan-data/SKILL.md](.agents/skills/scan-data/SKILL.md): label, split and file rules. Read it before any code touches scans, labels, training or metrics.
- [.agents/skills/verify-brainseg/SKILL.md](.agents/skills/verify-brainseg/SKILL.md): how to prove the app, data and models work. Follow it before calling a change to any of them done.
- [experiments/README.md](experiments/README.md): every question we tested and what we found. Read it before trying something new. Each new experiment gets its own numbered folder there.
- [docs/architecture/README.md](docs/architecture/README.md): how the website, API, queues and workers fit together, and which case operations are designed. Read it before designing or building any part of Cases.
- `sandbox/ui-prototype/index.html`: the approved look and flow, when present (it is not in Git). Match how it looks and behaves; write the code fresh.

## Rules

- **Models decide, words explain.** Type, confidence and size come only from model output. Explanation text rewords those values and adds none.
- **Honest results.** Say "No tumor region detected", which leaves open that one was missed. Report "Uncertain" when the models disagree or fall below the threshold. Label sample or simulated numbers as such on screen.
- **Every result is traceable.** Store the version of each model that produced it.
- **Patient data stays local.** Scans, weights and patient tables live in `data/`, outside Git, logs and third-party services. The one exception is the Overview page's sample in `frontend/public/sample-scan/`: a single de-identified, publicly licensed patient, approved by the owner. Ask before adding or replacing one.
- **Runs on both machines.** Model code picks its device at runtime: CUDA, then Apple MPS, then CPU.

## Making a change

1. Branch from an up-to-date `main`, which accepts changes only through pull requests. Name the branch `<kind>/<what-it-ships>`: the kind is `feature`, `bugfix`, `chore` or `docs`, then two or three words joined by hyphens, as in `feature/overview-page`. Never use a tool's name (`claude/`, `codex/`) or a generated suffix; rename such a branch before its first push.
2. Write the change with its tests: unit tests for logic in `backend/tests/unit/`, integration tests for API endpoints, storage and the pipeline in `backend/tests/integration/`. Both mirror the source folders. Every behaviour the change adds or alters has a test that fails without it.
3. Run `make format`, then `make check`.
4. Commit in sensible groups with Conventional Commit messages (`feat(backend): ...`).
5. Open a pull request. Its title is the kind of change, a colon, then a short description: `feat: add the Overview page` (`feat`, `fix`, `chore` or `docs`). Its description has three sections: What changed (and why), How it was verified, and Open questions, left out when there are none.
6. Merge once the Backend and Frontend checks are green, with a rebase merge so the commits stay separate.

## Conventions

- Backend code goes where [the backend's map](docs/architecture/backend/README.md#where-the-code-is) says: one folder in `api/` for each entity.
- Python dependencies go through `uv add` in `backend/`; frontend ones through `pnpm add` in `frontend/`.
- Comments are short and say why: the reason, the unit, the medical or ML idea a newcomer would miss. Clear names say what the code does. Every public Python function and class has a one-line docstring.
- When code hits a lint limit, split it into smaller named pieces. Silence a rule only where it is wrong for that line, naming the rule and the reason beside it.
- Colors come from `frontend/src/tokens.css`. Every screen works in light and dark; scans sit on `--film` black in both.
- On-screen text is plain English for someone with no medical training. Use these names: Check scans, Find tumor, Identify type, Explain; Dead core, Active tumor, Swelling.
- Every ADR in `docs/adr/` has these sections: Problem, Decision (including what we will build), Alternatives considered (and why not), How we will verify it, Consequences.
- Design each component with the owner before building it. Once they agree, document it in `docs/`, in the same change that builds it.

## Gotchas

- `ModuleNotFoundError: No module named 'brainseg'` on macOS: `backend/.venv` picked up the hidden file flag, and Python skips hidden `.pth` files. `make` targets and pytest already work around it. For any other `uv run python` command, set `PYTHONPATH=src` from `backend/`.
- `make dev` and `make check` need Docker running, for Postgres. Tests make their own temporary database and never touch your cases.
- The website uses port 5710, the API 8710 and Postgres 5712, all fixed, because the usual defaults collide with other local projects.

## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues, through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels, unchanged. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the root. See `docs/agents/domain.md`.
