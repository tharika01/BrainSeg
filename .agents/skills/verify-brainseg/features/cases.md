# Cases

Where someone starts a case and adds its scans. The rules are in `docs/adr/0006-manage-cases.md` and `docs/adr/0007-manage-case-scans.md`.

## Sub-features

- `create`: New case opens a draft with four empty rows, and never leaves a second blank one.
- `list`: every case, newest first, 10 to a page.
- `open`: one address for each case, at any status.
- `rename`: a new name, at any status.
- `add-scan`: one file for each of four rows, checked and shown with a picture.
- `delete`: erase a case for good, unless it is being analyzed.
- `scans-together`: say when saved scans don't line up, or are the same scan twice.
- `sample-patient`: fill a blank case with the one public patient anyone can try.
- `change-scan`: replace or remove a scan, or stop an upload.

## How to get to it

- The Cases tab, or `http://localhost:5710/#cases`.
- A later page of the list: `http://localhost:5710/#cases?page=2`.
- One case: `http://localhost:5710/#cases/<case ID>`.

## Driving it

- **Create.** Click New case. The heading is `case-` and the first six characters of the ID in the address. The page shows Draft, four rows that say "Not added yet", and "Still needed: T1, T1 with contrast, T2, FLAIR".
- **No second blank case.** Click the back arrow, then New case again. The same case opens.
- **Reload.** Reload a case's page. It opens the same case.
- **Broken link.** Open `#cases/not-an-id`. It says the link doesn't look right and offers Go to Cases.
- **List.** Each row shows the name, where the case has got to, and its status. Clicking anywhere on the row opens the case.
- **Pages.** With more than 10 cases, page numbers appear below the list. Go to page 2, open a case, then press Back: page 2 shows again. Open `#cases?page=99`: the last page shows. `#cases?page=zero` says the link doesn't look right.
- **Rename.** On a case, click Rename. The box holds the current name, and a note asks not to use a patient's real name. Save an empty name, then one over 80 characters: each is refused with the reason, and what was typed stays. Save "Class demo": the heading and the browser tab change. Escape and Keep the old name both close the box and change nothing, and focus returns to Rename.
- **A renamed case is used.** Rename a blank case, then click New case on the list: a different case opens.
- **Add a scan.** Each row has a hidden file input named after it, such as "T1 file". Give it a `.nii` or `.nii.gz`. The row ends with a picture and our file name, `case-7f3a9c_t1.nii.gz`. The tumor in the sample patient is on the left of the picture.
- **Progress.** On one computer an upload is too quick to see. Slow the connection, in Chrome's network tools or with a small relay, and each row shows its own percentage, then "Checking your scan".
- **Refused files.** Text renamed to `.nii`, a cut-off `.nii.gz`, and a scan with the wrong size and spacing each get their own reason in red, and the row still offers Choose file. Files over 50 MB are refused at once.
- **Replace.** A good file changes the picture at once. A refused one leaves the earlier scan, and its reason ends "Your earlier scan is still here."
- **Remove.** The row empties without asking, and the keyboard focus moves to Choose file.
- **Stop.** Press it during a slowed upload, for an empty row and for a filled one. The row goes back to how it was. `find data/files -type f` shows only the files still in use, and `data/files/unfinished` is empty.
- **Leave during an upload.** During a slowed upload, open Overview, then go Back. The row still shows its progress and Stop, and then the scan.
- **Back arrow.** From page 2 of the list, open a case and click the arrow: page 2 shows again.
- **Leaving during an upload.** The browser asks first, and only while a file is uploading. It asks only after a real click on the page, so a script can't trigger it.
- **A crash.** `tests/integration/api/scans/test_protect_uploads.py` starts a real API and kills it at four moments. To try it by hand, kill the API during a slowed upload and start it again: the row is as it was, and the leftover stays in `data/files/unfinished` until it is a day old.
- **All four in.** Start analysis turns on. The Cases list shows "4 of 4 scans added" and the T1 picture.
- **Scans that don't belong together.** Add three scans of the sample patient, then a made-up scan that sits somewhere else: only that row is named. Add the T1 file as T2 too: both rows are named. Start analysis gives the problem as its reason. Put the right files back and each message goes away.
- **Sample patient.** It needs the patient's four scans in `data/raw/ucsf-pdgm/UCSF-PDGM-0103/`. On a blank case, click Use the sample patient. All four rows fill, the instructions go, and a notice says our models learned from this patient. Remove or replace scans: the notice stays until the last sample scan is gone. Rename a blank case, or rename that folder and reload: the button isn't offered.
- **Delete.** The question starts on Keep it. Delete case returns to the page of the list you came from, and `data/files/saved/cases/` has nothing of that case left.
- **Delete while analyzing.** Set it in the database: `update cases set status = 'analyzing' where name = '…'`. After a reload the page has neither Rename nor Delete, and on the list Delete is off and says why. Set it while the question is open to see the refusal. Set it back afterwards.
- **Database down.** Run `docker compose stop postgres`, then click New case. It says the case couldn't be created. Run `make database`, then click Try again: the case opens.

## Gotchas

- `backend/tests/helpers/made_up_scans.py` makes full-size good and bad scan files. Real ones are in `data/raw/`: use only the sample patient, 0103, in screenshots.
- Uploads are kept in `data/files/`. Deleting it by hand leaves cases pointing at nothing.
- Cases stay in the database between runs, so New case may open a blank one from earlier. That is the rule, not a fault.
- Stopping Postgres also stops any tests or other checkout using it.
