# Submission checklist — DSC293 · Project 14/35 · Shelf Stock Level Forecast

Everything the brief asks for, where it lives, and how to prove it in one command.
Read this first; it is the map for a teacher, a demo, or a viva.

---

## 0. The printed brief, line by line

| Printed item | Status | Where to check |
|---|---|---|
| Decision question — stock remaining at the next check | done | report p.1, slide 2, dashboard header |
| Manual collection — 2–3 popular items, before/after sale periods, 14 days | done — real log, 3 items × 4 checks over a 14-day window (11 observed days) | `data/raw/shop_log_14days.csv`, `docs/DATA_REVIEW_store_log.md` |
| Dataset fields — date, item_code, slot, stock_count, restocked | done (plus a `note` column for audit) | `data/raw/README.md` |
| ML task — regression: remaining count | done | target `remaining_count`, `data/processed/modelling_dataset.csv` |
| 3 ML models — Linear Regression, Decision Tree, Random Forest | done | `src/dsf/train.py`, `outputs/models/metrics.json` |
| Dashboard — stock trajectories, low-stock alert, model MAE | done | `src/dsf/dashboard_app.py`, `/` |
| Safety / fallback — train-only sampling within measured stock ranges; no item-level commercial data without consent | done — range guard returns 422 outside training ranges; shop/products pseudonymised | `metrics.json → train_stock_ranges`, report §3 and §6 |
| 4-week work plan — W1 approve + start logs, W2 continue data, W3 finish + EDA + 3 models, W4 app + GitHub + PDF + PPT | done — status per week | report §8 |
| Submit — GitHub + working dashboard + model comparison + PDF + PPT + handwritten notes | done, except the two items only you can add: group REG/members and the evidence scans | repository, `outputs/reports/`, `docs/SUBMISSION_DETAILS.md`, `evidence/` |

---

## 1. Brief requirement → artefact

| Brief requirement | Where it is | How to check |
|---|---|---|
| **GitHub repository** | `github.com/Nemat-commits/DSF` | clone, then `bash run_all.sh` |
| **Group REG # / members** (printed brief) | `GROUP_REG` / `GROUP_MEMBERS` in `src/dsf/config.py` → PDF p.1, slide 1, dashboard footer | `docs/SUBMISSION_DETAILS.md` |
| Decision question: *stock remaining at the next check* | README, report p.1, dashboard header, slide 2 | target `remaining_count` in `data/processed/modelling_dataset.csv` |
| **Manual log**: `date, item_code, slot, stock_count, restocked` | `data/raw/shop_log_14days.csv` (129 rows, 3 items, 11 observed days) | `python -m dsf.validate_log` |
| Real shelf behaviour (refills, a stockout, evening demand) | `outputs/figures/eda_*.png` | report §2 |
| **Linear Regression, Decision Tree, Random Forest** | `src/dsf/train.py`, `outputs/models/*.joblib` | `python -m dsf.train` |
| Model comparison + persistence baseline | `outputs/models/metrics.json`, `outputs/figures/model_mae.png` | report §4, slide 8 |
| **Dashboard**: trajectories, low-stock alert, model MAE | `src/dsf/dashboard_app.py`, `dashboard/templates/index.html` | `python -m dsf.dashboard_app` → `:5000` |
| **PDF report** | `outputs/reports/DSC293_Shelf_Stock_Forecast_Report.pdf` (7 pages) | open |
| **PPT deck** | `outputs/reports/DSC293_Shelf_Stock_Forecast_Slides.pptx` (12 slides) | open |
| **Handwritten notes** | `outputs/reports/handwritten_notes_facsimile.pdf` (3 pages) | open — labelled facsimile, not original field notes |
| Safety / privacy: no item-level commercial data shared | provenance notice in README, report p.1, slides 1 & 3, dashboard banner | `grep -riE "lay|match box|egg tray|azan" data/raw/shop_log_14days.csv` returns nothing |
| **Safety fallback: train-only sampling within measured stock ranges** | `metrics.json → train_stock_ranges`, `dashboard_app.api_predict` (HTTP 422 outside the range), report §3 | `test_scores_are_limited_to_measured_training_ranges` |
| Real data (the brief's preferred path) | `docs/DATA_REVIEW_store_log.md` | states exactly which days are missing and which single number was inferred |
| **Evidence of collection** | `evidence/` — your scans/photos, added separately | `evidence/README.md` (consent slip stays private) |

## 2. Headline numbers

| | |
|---|---|
| Log | 129 rows · 3 items · 11 observed days of a 14-day window (2026-11-26 → 2026-12-09) · 4 checks/day |
| Missing | 3 days with no visit (shop shut 30 Nov & 1 Dec; visit missed 6 Dec) and 3 midday checks on 4 Dec — absent, not invented |
| Refills | 26 events, 293 units; 1 inferred refill (+6, ITEM-B, 3 Dec), 25 written down |
| Stockouts | 1 check at zero: ITEM-B, 28 Nov midday |
| Split | training through 5 Dec (93 rows), test 7–9 Dec (33 scored checks), no shuffling |
| **Linear Regression (best of the three)** | MAE **2.73** units · RMSE 3.86 · R² 0.69 |
| Decision Tree | MAE 2.76 · RMSE 3.68 · R² 0.72 |
| Random Forest | MAE 2.87 · RMSE 4.05 · R² 0.66 |
| **Persistence baseline** | MAE **2.58** · RMSE 3.94 · R² 0.68 |
| Result | **No trained model beats the naive rule**; best of the three is 0.15 units worse |
| Low-stock threshold | 6 units (9 of 129 logged checks; 4 of 33 held-out checks) |
| Tests | 13 passing (`pytest -q`) |

## 3. Reproduce everything

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
bash run_all.sh                     # validate log → features → train → reports → tests
PYTHONPATH=src .venv/bin/python -m dsf.dashboard_app --host 0.0.0.0 --port 5000
```

`run_all.sh` validates the working log instead of regenerating it, and it fails if the
log stops matching `config.GAP_DAYS`. `python -m dsf.generate_data` writes the
*alternative* simulated baseline to `data/raw/simulated_baseline_14days.csv` and never
overwrites the working log.

## 4. Dashboard — what a reviewer should see

| Route | Shows |
|---|---|
| `/` | 4 KPI cards, model selector, trajectories with held-out forecasts, low-stock alert list, MAE table, predictor form, raw log |
| `/api/metrics` | the same numbers as `metrics.json` |
| `/api/series?model=linear_regression` | one point per check, observed + forecast |
| `/api/alerts?threshold=6` | low-stock decisions with the forecast that triggered them |
| `POST /api/predict` | `{"item_code","slot","stock_count","restocked"}` → predicted remaining count, plus **every model side by side** and the persistence baseline; returns **422** if the input is outside the training ranges |
| `/figures/<name>.png` | the six report figures, served from `outputs/figures` |

## 5. Five-minute demo, in order

1. **Open the dashboard.** Point at the banner: *PSEUDONYMISED STORE LOG*. Say that the
   shop and product names were removed on import and the mapping is not in the repo.
2. **Trajectories**: pick ITEM-B and find 28 Nov — the only true stockout — then the
   refill that follows. Point at the longer gaps around 30 Nov–2 Dec and 6–7 Dec.
3. **Alerts**: threshold 6 → 4 alerts on the three held-out days.
4. **MAE table**: linear 2.73, tree 2.76, forest 2.87, persistence 2.58. Say the
   sentence out loud: *the naive rule wins, and that is the finding*.
5. **Predictor**: enter 12 units, `post_morning`, predict → next-check estimate from
   all three models side by side. Then try 999 units and show the range guard refusing
   it: the model is only scored where the training window has evidence.
6. **Report p.1** for provenance, **p.5** for the comparison, **p.7** for limitations.
7. **Notes PDF** last: the page of “questions to expect”.

## 6. Limitations to say before anyone asks

- One shop, 11 observed days, 3 items, 33 scored test checks: evidence about the
  *method*, not a general forecasting claim.
- The shop was shut on 30 Nov and 1 Dec and the visit was missed on 6 Dec; those days
  are empty. One midday check on 4 Dec is missing too.
- One refill was inferred from the counts (+6, ITEM-B, 3 Dec) and is marked in `note`.
- Only one stockout, so alert precision cannot be estimated.
- No prices or margins: the alert cannot weigh a lost sale against holding stock.
- The 6-unit alert level is a policy choice, not a learned threshold.
- Scoring is limited to the stock/refill ranges measured in training (train-only
  fallback); a shelf outside those ranges is a question this project cannot answer.
- Random Forest overfits (train 1.76 vs test 2.87); all three models lose to
  persistence. That is a finding, not a bug.

## 7. If another shop's log arrives

```bash
PYTHONPATH=src .venv/bin/python -m dsf.import_log my_log.md \
    --out data/raw/shop_log_14days.csv          # maps columns, codes products
PYTHONPATH=src .venv/bin/python -m dsf.validate_log
# update GAP_DAYS / GAP_REASONS in src/dsf/config.py for that shop's closed days
bash run_all.sh
```

Report, slides, figures, notes and dashboard rebuild from the new log with no other
code change. The collection kit is `docs/FIELD_VISIT_SCRIPT.md`,
`outputs/reports/field_visit_kit.pdf` and
`outputs/reports/field_log_blank_template.pdf`. Put that collection's evidence in
`evidence/` following its README, and set the group line before handing in
(`docs/SUBMISSION_DETAILS.md`).
