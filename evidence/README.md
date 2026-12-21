# Evidence — the files you add before submission

This folder is the proof that the log was kept in a shop, plus the scanned handwritten
notebook. The pipeline never reads it, so adding files cannot change the models, the
report or the dashboard. The repository ships the folder empty on purpose: the evidence
is yours to add, and it must be checked for personal and commercial details before it is
committed.

## Required before hand-in

| Evidence | Exact path | Status |
|---|---|---|
| **Handwritten notebook**, 8–15 pages, your own handwriting, scanned in order | `evidence/handwritten_notebook.pdf` | **you must add this**; a 12-page outline is in `docs/HANDWRITTEN_NOTEBOOK_GUIDE.md` |
| Scans/photos of the filled log sheets | `evidence/2026-11-26_log_page.jpg`, … or `evidence/log_sheets.pdf` | you must add this |
| A short, anonymous collection note (who asked, when permission was given, which days were closed) — **no names** | `evidence/collection_note.md` | you must add this |
| A dated shelf photo for a few checks (only if the shopkeeper allowed photos) | `evidence/2026-11-28_post_check_ITEM-B.jpg` | optional |

The generated `outputs/reports/study_notes_facsimile.pdf` is a **study aid only**.
It is not original handwriting and must not be submitted as the notebook. Rename or
delete it if your course checks for generated notes.

## Already captured for you

The two dashboard screenshots embedded in the report and deck are generated from the
running app:

- `outputs/figures/dashboard_home.png`
- `outputs/figures/dashboard_predict.png`

They are not evidence of field collection; they are evidence that the frontend works.
You can recapture them from your own machine after any dashboard change (open `/`, take a
screenshot; use the what-if form for the second one).

## What must NOT go in this folder

- **The consent slip or anything with the shopkeeper's name, signature, thumbprint,
  phone number or the shop's name.** Keep that private, with the original file.
- Photos with customers, staff, receipts, price tags or supplier labels.
- Product packaging that shows brand names or prices, unless it is cropped out.
- The raw CSV with real product names. The working log is already pseudonymised; add
  the original nowhere.

If a photo shows the shop name or a real product name, crop or blur it before adding.
The project's promise is anonymous counts only.

## How the evidence is used

The report describes a **pseudonymised store log** and does not claim photographs as
evidence. In the viva/demo, describe the scans as the source record for the counts and
keep the claim precise: *these pages are the sheets the counts were copied from*. The
`note` column in `data/raw/shop_log_14days.csv` is the audit trail inside the data; this
folder is the audit trail outside it.

## Naming and size

Keep images under ~2 MB each (resize phone photos before committing). Page scans are
enough; there is no need to upload every photo at full resolution. If the course asks
for a single evidence PDF, combine the log pages into `evidence/log_sheets.pdf`.
