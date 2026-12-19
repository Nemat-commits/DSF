# DSC293 — Shelf Stock Level Forecast

**Project 14/35 · Food & Shops · 4-week capstone**

Decision question: *estimate how many units will remain on the shelf at the next check.*
The submission contains a 14-day before/after-sale log, EDA, three regression models
with a chronological comparison, a working Flask dashboard, a PDF report, a PPT deck
and a handwritten-style notes sheet.

> ## Data provenance — read this first
> The log analysed here is a **written 14-day scenario dataset**, supplied for this
> exercise and then anonymised. Product and shop names were replaced by
> `ITEM-A/B/C`, the shop column was dropped, dates were moved into the past
> (2026-11-07 → 2026-11-20, weekday alignment preserved) and three refills that were
> only noted as "unknown" were reconstructed from the counts. It is **not** a field
> record: no shop was visited, no shopkeeper was interviewed, no photographs are
> presented as evidence, and no prices, brands, suppliers or identities are stored.
> Three things follow from that: the method and pipeline are validated, the shop is
> not; the source file's own dates were in the future, so they were shifted rather
> than presented as trading history; and any real consented log replaces
> `data/raw/shop_log_14days.csv` with no code change —
> `python -m dsf.import_log <your file> --out data/raw/shop_log_14days.csv` converts
> a CSV, Excel export or pasted markdown table, and
> `python -m dsf.validate_log` checks it. `docs/DATA_REVIEW_supplied_scenario.md`
> records every defect found and every fix applied. The collection kit —
> `docs/FIELD_VISIT_SCRIPT.md` (what to say, English/Roman Urdu/Urdu),
> `outputs/reports/field_visit_kit.pdf` (printable, with a permission slip) and
> `outputs/reports/field_log_blank_template.pdf` — is how a genuine log gets
> gathered.

## Results (chronological holdout: train days 1–10, test days 11–14)

| Model | Test MAE ↓ | RMSE ↓ | R² ↑ |
|---|---:|---:|---:|
| **Decision Tree (best)** | **2.43** | 4.32 | 0.405 |
| Linear Regression | 2.89 | 3.77 | 0.548 |
| Random Forest | 3.02 | 4.56 | 0.338 |
| Persistence baseline ("next = now") | 3.64 | 5.25 | 0.121 |

The decision tree beats "next check = this check" by 33%, which is a real, usable
margin rather than a rounding difference. Random Forest loses here despite six
hyper-parameter configurations being tried (best ≈3.5 MAE): with 165 rows and a
shelf that sits at zero for a third of one item's checks, the ensemble overfits —
train MAE 1.35 against test 3.02 is the clearest evidence. Reporting the tree as
the winner is the honest outcome of a comparison, not a selection error.

Low-stock threshold: **4 units**, chosen from this shelf (median 8 units on display,
one evening's median sale 5). The old 20-unit level flagged 100% of forecasts and
would have made the alert meaningless.

## Quickstart

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

PYTHONPATH=src .venv/bin/python -m dsf.validate_log    # check the working log first
PYTHONPATH=src .venv/bin/python -m dsf.features        # next-check target + features
PYTHONPATH=src .venv/bin/python -m dsf.train           # 3 models, metrics, figures
PYTHONPATH=src .venv/bin/python -m dsf.make_reports    # PDF, PPTX, notes
PYTHONPATH=src .venv/bin/python -m dsf.dashboard_app   # dashboard on :5000
```

Or run everything except the server with `bash run_all.sh` (it validates the
working log, trains, rebuilds every deliverable and runs the tests).

Swap in a different log at any time — a real consented one included:

```bash
PYTHONPATH=src .venv/bin/python -m dsf.import_log my_log.md \
    --out data/raw/shop_log_14days.csv --shift-days 42
```

`python -m dsf.generate_data` still writes the alternative seeded simulation to
`data/raw/simulated_baseline_14days.csv`; it never overwrites the working log.
Tests: `.venv/bin/python -m pytest -q` (the test configuration adds `src` to the path).

**For marking or a demo, open `docs/SUBMISSION_CHECKLIST.md`** — it maps every brief
requirement to its file, lists the headline numbers, gives a five-minute dashboard
walkthrough, and states the limitations up front.

## Repository map

```
data/raw/shop_log_14days.csv          # exact brief schema: date, item_code, slot, stock_count, restocked
data/raw/README.md                    # data dictionary + provenance
data/raw/simulated_baseline_14days.csv # alternative seeded simulation (not the working log)
data/raw/field_log_template.csv       # blank five-column sheet for a real collection
data/processed/                       # feature table and held-out predictions
src/dsf/                              # simulator, features, training, evaluation, dashboard, reports
outputs/figures/                      # EDA and model charts
outputs/models/                       # three joblib pipelines + metrics.json
outputs/reports/                      # PDF report, PPTX slides, notes, blank field log
docs/DATA_COLLECTION_PROTOCOL.md      # consent + real 14-day collection protocol
docs/FIELD_VISIT_SCRIPT.md            # exact words to say, counting rules, photo rules
docs/DATA_REVIEW_supplied_scenario.md # what was wrong with the supplied file and how it was fixed
docs/SUBMISSION_CHECKLIST.md         # brief requirement → artefact map, demo script, limitations
dashboard/templates/index.html        # dashboard UI
tests/                                # schema, pipeline and dashboard smoke tests
assets/fonts/                         # Caveat font (SIL OFL) for the notes facsimile
```

## Dashboard

`http://localhost:5000` (server binds `0.0.0.0` for the Arena live preview) shows:
stock trajectories with held-out forecasts, model-switchable low-stock alerts with a
threshold slider, the MAE comparison, a recent-log table and a form that scores a
what-if next check. All browser calls use relative URLs.

## Deliverables

- `outputs/reports/DSC293_Shelf_Stock_Forecast_Report.pdf` — 6-page report
- `outputs/reports/DSC293_Shelf_Stock_Forecast_Slides.pptx` — 12-slide deck
- `outputs/reports/handwritten_notes_facsimile.pdf` — handwritten-style **study notes
  facsimile** (generated, not forged field notes; labelled as such on the page)
- GitHub repository + this branch, working dashboard, model comparison, dataset

## Git

Work happens on the current branch `arena/c103ef4d-dsf`:

```bash
git status
git add -A && git commit -m "Complete shelf stock forecast capstone"
git push origin arena/c103ef4d-dsf
```

## Google Drive note

The connected Drive has heavy files already organised in folders. Largest items
found: `ScientificCalculatorPro-3.1.0-universal.apk` (52.4 MB) in **Scientific
Calculator Pro**, `terrastep-prototype-v0.1.10-debug.apk` (45.3 MB) and
`terrasteps-milestone30-v0.3.0-arm64-v8a-release.apk` (41.0 MB) in
**TerraSteps - FYP / 04_Builds_&_Defense_Archive**, and two `from-idea-to-app-with-claude-code`
MP4s (32.9 / 32.6 MB) in **From idea to app with Claude Code**. They were left
where they are. A new folder `DSC293_Shelf_Stock_Forecast` holds the uploaded
submission copies of the report, slides, notes, dataset and dashboard screenshot
where available.
