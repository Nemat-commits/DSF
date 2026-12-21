# Submission details — set these before handing in

The handbook asks for the group's members/registration numbers on the title page and asks
for a course, instructor and semester. The pipeline prints them from one place.

## 1. Set the cover fields

Open `src/dsf/config.py`:

```python
GROUP_REG = "FA23-BSE-088, FA23-BSE-105, FA23-BSE-081"
GROUP_MEMBERS = "Nemat Ullah, Saud Akbar Khan, Muhammad Waleed"

COURSE_TITLE = "DSC293 — Data Science Fundamentals"
INSTRUCTOR = "DSC293 course instructor"   # replace with the real instructor name
SEMESTER = "Fall 2026"
SUBMISSION_DATE = "19 December 2026"
```

`GROUP_REG` and `GROUP_MEMBERS` are comma-separated lists in the same order: the first
registration number belongs to the first member, and so on. The title page, first slide
and dashboard footer print:

> Group: Nemat Ullah (FA23-BSE-088) · Saud Akbar Khan (FA23-BSE-105) ·
> Muhammad Waleed (FA23-BSE-081)

If the lists have different lengths, the line falls back to separate `REG #` and
`Members` fields rather than guessing a pairing. The instructor name is deliberately a
neutral label until the group replaces it: guessing a person's name would be worse than
an obvious placeholder.

Rebuild the documents:

```bash
PYTHONPATH=src .venv/bin/python -m dsf.make_reports
```

## 2. Check the course fields

| Field | Value in this build | Where it prints |
|---|---|---|
| Course | `DSC293 — Data Science Fundamentals` | report title page, slide 1 |
| Instructor | `DSC293 course instructor` — **replace** | report title page, slide 1 |
| Semester | `Fall 2026` | report title page, slide 1 |
| Submission date | `19 December 2026` | report title page |
| Project | `14 / 35 · Food & Shops` | report title page, slide 1, footers |
| Group REG # / members | `config.GROUP_REG` / `config.GROUP_MEMBERS` | title page, slide 1, dashboard footer |
| Data | `data/raw/shop_log_14days.csv` — 129 checks, 3 items, 11 observed days | report, dashboard |
| Evidence | `evidence/` — scans + `handwritten_notebook.pdf` | report describes the log; evidence is separate |

## 3. Evidence you add yourself

| File | What it is | Where |
|---|---|---|
| `evidence/handwritten_notebook.pdf` | 8–15 handwritten pages, scanned in order | **required**; use `docs/HANDWRITTEN_NOTEBOOK_GUIDE.md` |
| `evidence/log_sheets.pdf` or daily JPGs | scans/photos of the filled log sheets | required if you have them |
| `evidence/collection_note.md` | anonymous note on permission and closed days | recommended |
| `evidence/2026-11-28_post_check_ITEM-B.jpg` | a dated shelf photo, only with permission | optional |

Do **not** upload the consent slip, the shop name, a real product name, a customer/staff
photo, or the original named CSV. Keep those private with the original file. The
generated `outputs/reports/study_notes_facsimile.pdf` is a study aid, not the
handwritten notebook.

## 4. Repository settings (only the group can do this)

1. Rename the repository to `DSC293-14-ShelfStockForecast`.
2. Make it **private**.
3. Invite the instructor as a reader.
4. Confirm every member is a collaborator and that the commit history shows each
   member's work (see `CONTRIBUTIONS.md`).

## 5. Final hand-in sequence

```bash
bash run_all.sh                          # rebuild every artefact, run all tests
PYTHONPATH=src .venv/bin/python -m dsf.dashboard_app --host 0.0.0.0 --port 5000
```

Then check `outputs/reports/`:

- `DSC293_Shelf_Stock_Forecast_Report.pdf` — 14 pages + 1 appendix
- `DSC293_Shelf_Stock_Forecast_Slides.pptx` — 15 slides
- `field_log_blank_template.pdf` / `field_visit_kit.pdf` — collection kit
- `study_notes_facsimile.pdf` — generated study aid, **not** the handwritten notebook

Submit: private GitHub repository + working dashboard + model comparison + PDF + PPT +
scanned handwritten notebook, with the cover fields set. The full requirement-to-file map
is `docs/SUBMISSION_CHECKLIST.md`.
