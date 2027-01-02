# Cases

Where someone starts a case and adds its scans. The rules are in `docs/adr/0006-manage-cases.md` and `docs/adr/0007-manage-case-scans.md`.

## Sub-features

- `create`: New case opens a draft with four empty rows, and never leaves a second blank one.
- `open`: one address for each case, at any status.

## How to get to it

- The Cases tab, or `http://localhost:5710/#cases`.
- One case: `http://localhost:5710/#cases/<case ID>`.

## Driving it

- **Create.** Click New case. The heading is `case-` and the first six characters of the ID in the address. The page shows Draft, four rows that say "Not added yet", and "Still needed: T1, T1 with contrast, T2, FLAIR".
- **No second blank case.** Click All cases, then New case again. The same case opens.
- **Reload.** Reload a case's page. It opens the same case.
- **Broken link.** Open `#cases/not-an-id`. It says the link doesn't look right and offers Go to Cases.
- **Database down.** Run `docker compose stop postgres`, then click New case. It says the case couldn't be created. Run `make database`, then click Try again: the case opens.

## Gotchas

- Cases stay in the database between runs, so New case may open a blank one from earlier. That is the rule, not a fault.
- Stopping Postgres also stops any tests or other checkout using it.
