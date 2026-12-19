# Submission checklist — DSC293 · Project 14/35 · Shelf Stock Level Forecast

Everything the brief asks for, where it lives, and how to prove it in one command.
Read this first; it is the map for a teacher, a demo, or a viva.

---

## 1. Brief requirement → artefact

| Brief requirement | Where it is | How to check |
|---|---|---|
| **GitHub repository** | `github.com/Nemat-commits/DSF` | clone, then `bash run_all.sh` |
| Decision question: *stock remaining at the next check* | README, report p.1, dashboard header, slide 2 | target `remaining_count` in `data/processed/modelling_dataset.csv` |
| **Manual log**: `date, item_code, slot, stock_count, restocked` | `data/raw/shop_log_14days.csv` (165 rows, 3 items, 14 days) | `python -m dsf.validate_log` |
| Realistic 14-day behaviour (refills, stockouts, weekend/evening demand) | `outputs/figures/eda_*.png` | report §2 |
| **Linear Regression, Decision Tree, Random Forest** | `src/dsf/train.py`, `outputs/models/*.joblib` | `python -m dsf.train` |
| Model comparison + persistence baseline | `outputs/models/metrics.json`, `outputs/figures/model_mae.png` | report §4, slide 8 |
| **Dashboard**: trajectories, low-stock alert, model MAE | `src/dsf/dashboard_app.py`, `dashboard/templates/index.html` | `python -m dsf.dashboard_app` → `:5000` |
| **PDF report** | `outputs/reports/DSC293_Shelf_Stock_Forecast_Report.pdf` (6 pages) | open |
| **PPT deck** | `outputs/reports/DSC293_Shelf_Stock_Forecast_Slides.pptx` (12 slides) | open |
| **Handwritten notes** | `outputs/reports/handwritten_notes_facsimile.pdf` (3 pages) | open — labelled facsimile, not original field notes |
| Safety / fallback: no item-level commercial data shared | provenance notice in README, report p.1, slides 1 & 3, dashboard footer | `grep -ri "tapal\|knorr\|azan" . --exclude-dir=.git --exclude-dir=.venv` returns nothing |
| Synthetic data (optional path in the brief) | `docs/DATA_REVIEW_supplied_scenario.md` | states exactly what was invented and what was derived |

## 2. Headline numbers

| | |
|---|---|
| Log | 165 rows · 3 items · 14 days (2026-11-07 → 2026-11-20) · 4 checks/day |
| Missing | 3 checks (one midday slot) — absent, not invented |
| Split | first 10 days train, last 4 days test, 45 scored checks, no shuffling |
| **Decision Tree (best)** | MAE **2.43** units · RMSE 4.32 · R² 0.41 |
| Linear Regression | MAE 2.89 · RMSE 3.77 · R² 0.55 |
| Random Forest | MAE 3.02 · RMSE 4.56 · R² 0.34 |
| Persistence baseline | MAE 3.64 · RMSE 5.25 · R² 0.12 |
| Improvement over baseline | **33%** |
| Low-stock threshold | 4 units (8 alerts on the held-out days) |
| Tests | 9 passing (`pytest -q`) |

## 3. Reproduce everything

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
bash run_all.sh                     # validate log → features → train → reports → tests
PYTHONPATH=src .venv/bin/python -m dsf.dashboard_app --host 0.0.0.0 --port 5000
```

`run_all.sh` validates the working log instead of regenerating it.
`python -m dsf.generate_data` writes the *alternative* simulated baseline to
`data/raw/simulated_baseline_14days.csv` and never overwrites the working log.

## 4. Dashboard — what a reviewer should see

| Route | Shows |
|---|---|
| `/` | 4 KPI cards, model selector, trajectories with held-out forecasts, low-stock alert list, MAE table, predictor form, raw log |
| `/api/metrics` | the same numbers as `metrics.json` |
| `/api/series?model=decision_tree` | one point per check, observed + forecast |
| `/api/alerts?threshold=4` | low-stock decisions with the forecast that triggered them |
| `POST /api/predict` | `{"item_code","slot","stock_count","restocked"}` → predicted remaining count, plus **every model side by side** and the persistence baseline |
| `/figures/<name>.png` | the six report figures, served from `outputs/figures` |

## 5. Five-minute demo, in order

1. **Open the dashboard.** Point at the banner: *anonymised scenario data — not a
   field record*. Say it first, unprompted.
2. **Trajectories**: pick ITEM-B, find a stockout, then the refill that follows.
3. **Alerts**: threshold 4 → 8 alerts on the four held-out days.
4. **MAE table**: tree 2.43, forest 3.02, baseline 3.64 — 33% better than
   "next check = this check", and the forest lost.
5. **Predictor**: enter 18 units, `post_morning`, predict → next-check estimate.
6. **Report p.1** for the provenance box, **p.6** for limitations and next steps.
7. **Notes PDF** last: the page of "questions to expect".

## 6. Limitations to say before anyone asks

- One shop, 14 days, 3 items: evidence that the *method* works, not a general
  forecasting claim.
- The log is a written scenario, not a field record; no photographs are claimed
  as evidence and no shopkeeper consent is claimed.
- Three refills were reconstructed from the counts (marked in `note`); three
  checks are missing.
- ITEM-B sits at zero in 18 of 55 checks, so MAE flatters every model and R²
  stays low.
- The 4-unit alert level is a policy choice, not a learned threshold.
- Random Forest loses on this sample size; that is a finding, not a bug.

## 7. If a genuine consented log arrives

```bash
PYTHONPATH=src .venv/bin/python -m dsf.import_log my_log.md \
    --out data/raw/shop_log_14days.csv          # maps columns, codes products
PYTHONPATH=src .venv/bin/python -m dsf.validate_log
# then set DATA_IS_SIMULATED = False in src/dsf/config.py
bash run_all.sh
```

Report, slides, figures, notes and dashboard rebuild from the new log with no
other code change. The collection kit is `docs/FIELD_VISIT_SCRIPT.md`,
`outputs/reports/field_visit_kit.pdf` and
`outputs/reports/field_log_blank_template.pdf`.
