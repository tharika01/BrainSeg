# BrainSeg

BrainSeg reads a brain MRI, outlines the tumor, suggests which of three glioma types it is, and explains the result in plain language. It is a student project for learning and demonstration. **It is not a medical device and must not be used for diagnosis.**

## How it works

```mermaid
flowchart LR
    A["Four MRI scans<br/>T1, T1 contrast, T2, FLAIR"] --> B["Check<br/>all four line up"]
    B --> C["Find tumor<br/>MONAI's model outlines it"]
    C --> D["Identify type<br/>measurements and DenseNet"]
    D --> E["Explain<br/>plain sentences"]
```

The answer is one of glioblastoma (IDH-wildtype), astrocytoma (IDH-mutant), oligodendroglioma, or **uncertain** when the models disagree or aren't confident.

## Status

**The models are trained and compared**, and the [Overview page](docs/architecture/frontend/overview-page.md) shows how they scored. The app doesn't use them yet. Cases can be created, renamed, deleted and filled with scans or a sample patient. The analysis is [being built](docs/architecture/README.md): it can be started, finds the tumor, identifies its type and explains the result, so far with a real outline model at most, and a made-up tumor type.

## Run it

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/) 24, [pnpm](https://pnpm.io/) and [Docker](https://docs.docker.com/get-started/get-docker/), which runs the Postgres database. Start Docker first.

```bash
make setup
```

```bash
make dev
```

This runs the API, the website and the two workers that find the tumor and identify its type. It also starts Postgres and brings its tables up to date. One Ctrl-C stops everything except Postgres. Then open http://localhost:5710. The API's own documentation is at http://localhost:8710/docs.

### Trying it before the first release

No release is in use yet, so Start analysis says so. Until then, the trial models find the tumor with the real outline model, MONAI's, and make up its type. Allow made-up values in the terminal you use:

```bash
export BRAINSEG_STAND_IN=1
```

```bash
make trial-release
```

```bash
make dev
```

The page says that the outline is real and the type is made up. This needs the outline model's file, `data/models/monai-brats-0.5.5/model.pt`. Without it, `make stand-in-release` makes up everything, and labels it all "Made-up values."

### The database password

The first run writes a random password to `.env`, which stays out of Git. `compose.yaml` and the API both read it from there. Another worktree copies the main checkout's `.env`, because they share one Postgres.

Postgres remembers the password it was first set up with. If `.env` is lost or changed, give Postgres the new one. Your cases stay as they are:

```bash
. ./.env && docker compose exec -T postgres psql -U brainseg -c "ALTER ROLE brainseg PASSWORD '$POSTGRES_PASSWORD'"
```

Before committing, run every check:

```bash
make check
```

GitHub runs the same checks on every pull request to `main`. To fix formatting and simple problems automatically:

```bash
make format
```

## What's where

| Path | What it holds |
|---|---|
| `backend/` | Python: the API, the analysis pipeline and model training |
| `frontend/` | The website, in React and TypeScript |
| `docs/` | How each part works and why, written as we build it |
| `AGENTS.md`, `.agents/` | Instructions for coding agents such as Claude Code and Codex |
| `experiments/` | Every question we tested, why, and what we found |
| `data/` | Datasets on your own machine. Never in Git |
| `sandbox/` | Rough work and prototypes. Never in Git |

## Data

Training uses two public datasets, both under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/):

- [UCSF-PDGM](https://doi.org/10.7937/tcia.bdgf-8v37), from the University of California, San Francisco
- [UTSW-Glioma](https://doi.org/10.7937/dfae-1b86), from UT Southwestern Medical Center

Both are published by [The Cancer Imaging Archive](https://www.cancerimagingarchive.net/). Never try to identify a patient from them.
