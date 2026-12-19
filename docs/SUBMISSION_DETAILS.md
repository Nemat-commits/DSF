# Submission details — fill these in before handing in

The printed brief asks for the **group REG # and members** on the cover. Nothing in the
pipeline can invent those, so they live in one place and print themselves onto the
report, the deck and the dashboard footer.

## 1. Set the group line

Open `src/dsf/config.py` and fill in:

```python
GROUP_REG = "2023-CS-123"                 # your registration number(s)
GROUP_MEMBERS = "Ayesha Khan, Bilal Ahmed"  # names as the course expects them
```

Then rebuild the documents:

```bash
PYTHONPATH=src .venv/bin/python -m dsf.make_reports
```

The PDF title page, the first slide and the dashboard footer now carry that line. Left
blank, they print fill-in underscores so the report is never wrong, just incomplete —
which is what you want if the group is finalised late.

## 2. Check the course fields

| Field | Where it comes from |
|---|---|
| Course / project | `DSC293 · Pakistan Field Capstone · Project 14/35` — fixed in the report and deck |
| Decision question | report p.1, slide 2, dashboard header |
| Data | `data/raw/shop_log_14days.csv` (129 checks, 3 items, 11 observed days of a 14-day window) |
| Group REG # / members | `config.GROUP_REG` / `config.GROUP_MEMBERS` via `group_line()` |
| Evidence | `evidence/` — your own scans/photos, added separately |

## 3. Add the evidence you are keeping private

Put the scans of the filled log sheets in `evidence/` and follow
`evidence/README.md`. Keep the consent slip, shop name and any customer/staff details
out of the repository. The report deliberately says it does not present photographs as
evidence; when you show them in the viva, describe them as the sheets the counts were
copied from.

## 4. Final hand-in sequence

```bash
bash run_all.sh                          # regenerates every artefact from the log
PYTHONPATH=src .venv/bin/python -m dsf.dashboard_app --host 0.0.0.0 --port 5000
```

Submit: GitHub repository + working dashboard + model comparison + PDF + PPT +
handwritten notes, with the group line set. The full brief-to-file map is
`docs/SUBMISSION_CHECKLIST.md`.
