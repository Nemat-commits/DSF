# Evidence — add your own scans and photos here

This folder is the place for the proof that the log was kept in a shop. The pipeline
never reads it, so adding images cannot change the models, the report or the dashboard.
The repository ships the folder empty on purpose: the evidence is yours to add, and it
must be checked for personal and commercial details before it is committed.

## What to add

| Evidence | Suggested file name | Why it matters |
|---|---|---|
| Scans/photos of the filled log sheets (one per page or per day) | `2026-11-26_log_page.jpg`, `2026-11-27_log_page.jpg`, … | shows the counts were written at the time, in the shop |
| A dated shelf photo for at least a few checks (only if the shopkeeper allowed photos) | `2026-11-28_post_midday_ITEM-B.jpg` | cross-checks a written count against what was on the shelf |
| A short note on the collection (who asked, when permission was given, which days were closed) — **no names** | `collection_note.md` | explains the three empty days and the one midday gap |
| A redacted photo of the printed brief/approval, if the course asks for it | `brief.jpg` | proves the scope was approved |
| Scans of handwritten notes, if you write them by hand | `notes_page_1.jpg`, `notes_page_2.jpg` | the brief asks for handwritten notes; the generated facsimile in `outputs/reports/` is the fallback if handwriting is not available |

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
evidence. When you add the images, mention them in the viva/demo as the source record
for the counts, and keep the claim precise: *these pages are the sheets the counts were
copied from*. The `note` column in `data/raw/shop_log_14days.csv` is the audit trail
inside the data; this folder is the audit trail outside it.

## Naming and size

Keep images under ~2 MB each (resize phone photos before committing). Page scans are
enough; there is no need to upload every photo at full resolution. If the course asks
for a single evidence PDF, combine the pages into `evidence/log_sheets.pdf`.
