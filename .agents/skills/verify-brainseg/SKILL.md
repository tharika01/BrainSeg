---
name: verify-brainseg
description: Prove that BrainSeg works by running it, beyond `make check`. Use before calling a change to the website, API, data pipeline or a model done, after training a model, and before a release.
---

# Verify BrainSeg

`make check` proves the code agrees with its tests. This proves the real thing works.

| What changed | Prove it with |
|---|---|
| Website or API | Launch, Doctor and Drive below, using the matching file in [features/](features/README.md) |
| Labels, split, outlines or prepared scans | [models.md](models.md), Data |
| Training code, or a newly trained model | [models.md](models.md), Training, then Scores |
| A rule for cases or scans in ADR 0006 or 0007 | `make check-design`, after changing the model to match ([how](../../../docs/design-models/README.md)) |
| A release, or the cutoff for "Uncertain" | [models.md](models.md), Release |

## Two rules

- **See it fail first.** Break the thing on purpose, watch the check fail, then undo the break. A check that has never failed proves nothing.
- **Findings stay findings.** Report what is wrong with the numbers seen. Never loosen a check to make it pass.

## Launch

The ports are fixed, so only one copy can run. Check that both are free:

```bash
lsof -nP -iTCP:5710 -iTCP:8710 -sTCP:LISTEN
```

If something is listening, it is the owner's copy or another session's. Ask before using or stopping it. If nothing is, run this in the background and keep its task or process number:

```bash
make dev
```

It needs `make setup` once, and Docker running. It starts Postgres, brings the tables up to date, and runs the API, the website and both workers. There is no login yet.

Your cases are in that database, and `make dev` in another checkout uses the same one. To look inside:

```bash
docker compose exec postgres psql -U brainseg
```

## Doctor

Ready means both of these answer. It takes a few seconds:

```bash
curl -sf localhost:8710/api/health && curl -sf -o /dev/null localhost:5710 && echo ready
```

Expect `{"status":"ok"}` and `ready`. The output also says `The outline worker is ready` and `The type worker is ready`. Then confirm that the branch being served is the one under test, with `git branch --show-current`.

## Drive

Use the browser tools on `http://localhost:5710`. Find things by role and name ("button, Switch to dark theme"), because positions change. Act as a visitor would: click, type and press keys.

After each action, read the page again and check the state it should have changed. Look at a screenshot for anything drawn: the 3D brain, scans and colors are invisible to text tools.

## Evidence

Save it in `sandbox/verification/<date>-<branch>/`, which Git ignores: `report.md` with each action, what was expected, what was seen and the commit tested, plus command output. Show screenshots in the conversation. Name anything skipped and why.

Never put scans or patient identifiers in a pull request. Its "How it was verified" section gives the checks and results in words.

## Clean up

Stop only the `make dev` you started, by its task or process number. Run the port check again and expect nothing. Postgres can keep running: it is shared with the tests and other checkouts. Keep the evidence.

## Keep this current

A change that adds a screen, endpoint, pipeline step or model check updates this guide in the same pull request, with the real command.
