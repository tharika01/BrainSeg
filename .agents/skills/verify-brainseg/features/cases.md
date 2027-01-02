# Cases

Where someone starts a case and adds its scans. The rules are in `docs/adr/0006-manage-cases.md` and `docs/adr/0007-manage-case-scans.md`.

## Sub-features

- `create`: New case opens a draft with four empty rows, and never leaves a second blank one.
- `list`: every case, newest first, 10 to a page.
- `open`: one address for each case, at any status.
- `rename`: a new name, at any status.

## How to get to it

- The Cases tab, or `http://localhost:5710/#cases`.
- A later page of the list: `http://localhost:5710/#cases?page=2`.
- One case: `http://localhost:5710/#cases/<case ID>`.

## Driving it

- **Create.** Click New case. The heading is `case-` and the first six characters of the ID in the address. The page shows Draft, four rows that say "Not added yet", and "Still needed: T1, T1 with contrast, T2, FLAIR".
- **No second blank case.** Click All cases, then New case again. The same case opens.
- **Reload.** Reload a case's page. It opens the same case.
- **Broken link.** Open `#cases/not-an-id`. It says the link doesn't look right and offers Go to Cases.
- **List.** Each row shows the name, where the case has got to, and its status. Clicking anywhere on the row opens the case.
- **Pages.** With more than 10 cases, page numbers appear below the list. Go to page 2, open a case, then press Back: page 2 shows again. Open `#cases?page=99`: the last page shows. `#cases?page=zero` says the link doesn't look right.
- **Rename.** On a case, click Rename. The box holds the current name, and a note asks not to use a patient's real name. Save an empty name, then one over 80 characters: each is refused with the reason, and what was typed stays. Save "Class demo": the heading and the browser tab change. Escape and Keep the old name both close the box and change nothing, and focus returns to Rename.
- **A renamed case is used.** Rename a blank case, then click New case on the list: a different case opens.
- **Database down.** Run `docker compose stop postgres`, then click New case. It says the case couldn't be created. Run `make database`, then click Try again: the case opens.

## Gotchas

- Cases stay in the database between runs, so New case may open a blank one from earlier. That is the rule, not a fault.
- Stopping Postgres also stops any tests or other checkout using it.
