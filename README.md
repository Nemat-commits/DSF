# DSC293 — Shelf Stock Level Forecast

**Project 14/35 · Food & Shops · 4-week capstone**

Decision question: *estimate how many units will remain on the shelf at the next check.*
The submission contains a real 14-day store log, EDA, three regression models with a
chronological comparison, a working Flask dashboard, a PDF report, a PPT deck and a
handwritten-style notes sheet.

> ## Data provenance — read this first
> The log analysed here is a **real store log** kept in one neighbourhood general
> store between **26 November and 9 December 2026**, supplied for this project. The
> import step pseudonymised it before anything entered the repository: the shop name
> and the three product names were replaced by `ITEM-A/B/C`, the shop column was
> dropped, and the product→code mapping is deliberately not stored here. What remains
> is a date, an anonymous code, a slot, two counts and a free-text note — no brand,
> price, supplier, customer or owner identity.
>
> The study window is 14 days but only **11 days carry counts**: the shop was shut on
> 30 Nov and 1 Dec, and the visit was missed on 6 Dec. Those days are declared in
> `src/dsf/config.py` (`GAP_DAYS`) and left empty rather than filled with invented
> numbers; one midday check on 4 Dec is absent for the same reason. `days_since_prev`
> tells the models when a row follows a gap, so a three-day sell-down is not read as
> one bumper evening.
>
> The log was supplied for an academic project on the understanding that only
> anonymous counts would be published. Any written permission belongs with the
> original file and is not reproduced in this repository.
> `docs/DATA_REVIEW_store_log.md` records every defect found in the supplied file and
> every fix applied; `data/raw/README.md` is the data dictionary.
>
> A different log replaces this one without touching the modelling code:
> `python -m dsf.import_log <your file> --out data/raw/shop_log_14days.csv` converts a
> CSV, Excel export or pasted markdown table, and `python -m dsf.validate_log` checks
> it. The collection kit — `docs/FIELD_VISIT_SCRIPT.md` (what to say,
> English/Roman Urdu/Urdu), `outputs/reports/field_visit_kit.pdf` (printable, with a
> permission slip) and `outputs/reports/field_log_blank_template.pdf` — is how another
> shop's log gets gathered.

## Brief cover fields

The printed brief asks for the group's **REG # and members**. Fill them once in
`src/dsf/config.py` (`GROUP_REG`, `GROUP_MEMBERS`), rebuild the reports, and the PDF,
the deck and the dashboard footer carry the line. Left blank, they print fill-in
underscores. See `docs/SUBMISSION_DETAILS.md`.

## Results (chronological holdout: training to 5 Dec, test 7–9 Dec)

| Model | Test MAE ↓ | RMSE ↓ | R² ↑ | Train MAE |
|---|---:|---:|---:|---:|
| **Linear Regression (best of the three)** | **2.73** | 3.86 | 0.69 | 3.18 |
| Decision Tree | 2.76 | 3.68 | 0.72 | 2.62 |
| Random Forest | 2.87 | 4.05 | 0.66 | 1.76 |
| **Persistence baseline ("next = now")** | **2.58** | 3.94 | 0.68 | — |

**None of the three trained models beats the persistence benchmark**, and that is the
honest headline. The best of them, linear regression, is 0.15 units worse than simply
repeating the current count. With 93 training rows and 33 scored test checks on one
shelf, the models do not add information beyond today's count. Random Forest shows
the clearest overfitting (train 1.76 vs test 2.87). The operational recommendation in
the report is therefore the naive rule plus a manual check, with the models as a
cross-check — not an automatic ordering system.

Low-stock threshold: **6 units**, chosen from this shelf (evening check median sell-down
3 units, refills start at a median of 7 units left, median refill 10). It flags 9 of
129 logged checks and 4 of the 33 held-out checks, so the alert stays meaningful.

**Safety fallback (train-only scoring).** The brief's optional fallback is implemented
rather than asserted: `outputs/models/metrics.json` records the stock and refill ranges
measured in the training window (ITEM-A 1–16 units, ITEM-B 0–29, ITEM-C 7–35), and the
dashboard refuses a what-if count or refill outside those ranges instead of
extrapolating. The held-out days all sit inside the measured ranges, and a test checks
both facts.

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

Set `GROUP_REG` and `GROUP_MEMBERS` in `src/dsf/config.py` before the final rebuild if
the cover needs your group details (`docs/SUBMISSION_DETAILS.md`).

Or run everything except the server with `bash run_all.sh` (it validates the working
log, trains, rebuilds every deliverable and runs the tests). Validation is strict: the
three closed/missed days pass only because they are declared in `config.GAP_DAYS`.

Swap in a different log at any time:

```bash
PYTHONPATH=src .venv/bin/python -m dsf.import_log my_log.md \
    --out data/raw/shop_log_14days.csv
```

`python -m dsf.generate_data` still writes the alternative seeded simulation to
`data/raw/simulated_baseline_14days.csv`; it never overwrites the working log.
Tests: `.venv/bin/python -m pytest -q` — 12 passing (the test configuration adds `src`
to the path).

**For marking or a demo, open `docs/SUBMISSION_CHECKLIST.md`** — it maps every brief
requirement to its file, lists the headline numbers, gives a five-minute dashboard
walkthrough, and states the limitations up front.

## Repository map

```
data/raw/shop_log_14days.csv           # working log: date, item_code, slot, stock_count, restocked, note
data/raw/README.md                     # data dictionary, provenance, documented gaps
data/raw/simulated_baseline_14days.csv # alternative seeded simulation (not the working log)
data/raw/field_log_template.csv        # blank five-column sheet for a new collection
data/processed/                        # feature table and held-out predictions
src/dsf/                               # importer, features, training, evaluation, dashboard, reports
outputs/figures/                       # EDA and model charts
outputs/models/                        # three joblib pipelines + metrics.json
outputs/reports/                       # PDF report, PPTX slides, notes, blank field log, visit kit
docs/DATA_COLLECTION_PROTOCOL.md       # consent + collection protocol for the next shop
docs/FIELD_VISIT_SCRIPT.md             # exact words to say, counting rules, photo rules
docs/DATA_REVIEW_store_log.md          # what was wrong with the supplied log and how it was fixed
docs/SUBMISSION_DETAILS.md             # cover fields, evidence pointer, hand-in sequence
docs/SUBMISSION_CHECKLIST.md           # brief requirement → artefact map, demo script, limitations
evidence/                              # place for your log-sheet scans and dated shelf photos (empty by design)
dashboard/templates/index.html         # dashboard UI
tests/                                 # schema, gap, pipeline and dashboard smoke tests
assets/fonts/                          # Caveat font (SIL OFL) for the notes facsimile
```

## Dashboard

`http://localhost:5000` (server binds `0.0.0.0` for the Arena live preview) shows:
stock trajectories with held-out forecasts, model-switchable low-stock alerts with a
threshold slider, the MAE comparison, a recent-log table and a form that scores a
what-if next check. All browser calls use relative URLs. The banner says
*PSEUDONYMISED STORE LOG*; there is no simulated-data claim to make.

## Deliverables

- `outputs/reports/DSC293_Shelf_Stock_Forecast_Report.pdf` — 7-page report
- `outputs/reports/DSC293_Shelf_Stock_Forecast_Slides.pptx` — 12-slide deck
- `outputs/reports/handwritten_notes_facsimile.pdf` — handwritten-style **study notes
  facsimile** (generated, not forged field notes; labelled as such on the page)
- GitHub repository + this branch, working dashboard, model comparison, dataset

## Git

Work happens on the current branch `arena/f7e971e7-dsf`:

```bash
git status
git add -A && git commit -m "Rework shelf stock forecast on the real store log"
git push origin arena/f7e971e7-dsf
```
