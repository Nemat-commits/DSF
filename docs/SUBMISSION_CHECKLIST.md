# Submission checklist — DSC293 · Project 14/35 · Shelf Stock Level Forecast

This is the map for a teacher, a demo or a viva: every handbook requirement, where it
lives, and how to prove it. The project is built from the 10-page DSC293 final capstone
handbook (Sections 01–10).

---

## 0. Mandatory package

| Deliverable | Where it is | Status |
|---|---|---|
| Dataset: raw + cleaned, data dictionary, collection notes | `data/raw/`, `data/processed/`, `data/raw/README.md`, `docs/DATA_AUDIT.md` | done (raw is pseudonymised; identifiable original stays private) |
| Source code: cleaning, EDA, features, models, evaluation, frontend | `src/dsf/`, `dashboard/`, `tests/` | done |
| Interactive frontend | Flask app on `:5000`; 5 charts, filters, 4 KPIs, comparison, predictor | done |
| Typed `report.pdf` **8–15 pages** | `outputs/reports/DSC293_Shelf_Stock_Forecast_Report.pdf` — **14 pages + 1 appendix** | done |
| `presentation.pptx` **10–15 slides** | `outputs/reports/DSC293_Shelf_Stock_Forecast_Slides.pptx` — **15 slides** | done |
| Handwritten notebook **8–15 pages**, scanned | `evidence/handwritten_notebook.pdf` | **you must write/scan**; guide in `docs/HANDWRITTEN_NOTEBOOK_GUIDE.md` |
| README / evidence: setup, dependencies, citations, limitations, responsibilities | `README.md`, `CONTRIBUTIONS.md`, `docs/`, `evidence/` | done |
| Private GitHub repo named `DSC293-[ProjectID]-[ShortTitle]`, instructor invited | GitHub settings | **you must set** — `DSC293-14-ShelfStockForecast`, private, invite instructor |

The only items that cannot be generated from the repository are the **handwritten
notebook**, the **field scans/photos**, the **instructor name**, and the **GitHub
private/rename/invite actions**. Everything else is in the build.

---

## 1. Report structure — the 12 required sections

| # | Handbook section | Page | What it contains |
|---|---|---|---|
| 1 | Title page | 1 | project, students + registration numbers, course, instructor, semester, date |
| 2 | Abstract | 2 | problem, source, method, key finding, contribution |
| 3 | Introduction | 2 | background, problem, stakeholder, objective, significance, scope |
| 4 | Dataset | 3 | source, period, sample, data dictionary, target, sample rows, gaps, sampling limits, privacy |
| 5 | Cleaning and preparation | 4 | audit table, duplicates/missing/invalid, transformations, encoding/scaling, train-only fitting, leakage |
| 6 | Exploratory analysis | 5 | six charts: trajectories, demand by slot, restocks, distribution, stock-vs-sales, daily demand |
| 7 | Modelling | 7 | target, features, chronological split, 3 models + baseline, settings, range guard, no synthetic data |
| 8 | Evaluation and comparison | 8 | metric definitions, comparison table, MAE chart, forecasts, residuals, three concrete errors, trade-offs, bootstrap, selected model |
| 9 | Frontend dashboard | 10 | two running-app screenshots, controls, 5 charts, comparison, predictor, acceptance test |
| 10 | Results and recommendations | 12 | findings, shopkeeper actions, decision impact, what would change the recommendation |
| 11 | Limitations | 13 | sample, gaps, bias, observer error, alert validation, economics, uncertainty, privacy, external validity, ethics |
| 12 | Conclusion and references | 13 | findings, 9 references, external/AI assistance, data/code availability |
| — | Appendix A | 15 | reproduction commands (additional, as the handbook allows) |

Report page count: **15 total (14 body + appendix)**, inside the 8–15-page window.

---

## 2. Presentation — the 15 required slides

| # | Slide | Visual |
|---|---|---|
| 1 | Title and team | group line, course/instructor/semester, provenance |
| 2 | Problem statement | decision question |
| 3 | Objective and scope | in/out of scope |
| 4 | Dataset and sources | counts, fields, gaps, privacy |
| 5 | Data quality / cleaning | audit table |
| 6 | Main EDA charts | stock trajectories |
| 7 | Patterns, anomalies and insights | demand by slot + restocks |
| 8 | Three models + baseline | settings table |
| 9 | Model comparison table and plot | MAE chart + table |
| 10 | Selected model and reasoning | persistence wins; bootstrap interval |
| 11 | Frontend dashboard screenshots / live demo | two running-app screenshots + demo steps |
| 12 | Recommendations / decision impact | trigger → action table |
| 13 | Limitations / ethics | bullets |
| 14 | Conclusion | findings + lesson |
| 15 | Q&A | questions + short answers |

---

## 3. Charts — the minimum standards

| Requirement | Count |
|---|---:|
| Purposeful charts across the report and results package (8–10) | **9 analytical PNGs** + 2 dashboard screenshots |
| Frontend charts (3–5) | **5** (trajectories, demand by slot, distribution, restocks, MAE) |
| Strong PPT visuals (4–6) | **6** (slides 6, 7, 9, 11) |

The nine analytical charts in `outputs/figures/`:

1. `eda_stock_trajectories.png` — sell-down/refill cycles.
2. `eda_sales_by_slot.png` — units sold per sale period.
3. `eda_restocks.png` — refill events and units by item.
4. `eda_stock_distribution.png` — shelf-count distribution by item.
5. `eda_stock_vs_sales.png` — shelf level vs units sold.
6. `eda_daily_sales.png` — units sold per observed day.
7. `model_mae.png` — MAE comparison with baseline line.
8. `actual_vs_predicted.png` — held-out forecasts vs actual.
9. `residuals.png` — forecast-error distribution.

Every chart has a title, labelled axes/units, a legend where needed, and a caption in the
report saying what it supports and what it does not establish.

---

## 4. Handwritten notebook (you must add)

The handbook requires **8–15 original handwritten pages**, scanned clearly, covering the
problem, variables, preprocessing, hand-drawn EDA, formulas, three models, a dashboard
wireframe, the selected model, limitations and reflection.

- Guide: `docs/HANDWRITTEN_NOTEBOOK_GUIDE.md` — a 12-page plan with the real numbers.
- Output path: `evidence/handwritten_notebook.pdf`.
- The generated `outputs/reports/study_notes_facsimile.pdf` is a **study aid**, not a
  substitute; do not submit it as the handwritten notebook.

---

## 5. Working dashboard — what a reviewer should see

| Component | Evidence |
|---|---|
| Project overview: problem, source, period, target user | header + overview panel |
| Interactive filter | model selector and threshold slider |
| KPI cards (≥3) | MAE, observations, items/days, alerts |
| Data views (3–5 charts) | trajectories + demand by slot + distribution + restocks + MAE |
| Model comparison (3 models + baseline) | table with MAE/RMSE/R²/train MAE |
| Prediction / recommendation | what-if form, every model's forecast, action text |
| Transparency | sample size, provenance, gaps, limitations, privacy |

Routes: `/`, `/api/metrics`, `/api/series`, `/api/alerts`, `POST /api/predict`,
`/api/log`, `/figures/<name>.png`.

Acceptance test:

1. Start with the documented command — app serves on `:5000`, banner says
   *PSEUDONYMISED STORE LOG*.
2. Change the model — trajectories and alerts update.
3. Move the threshold — band, KPI count and alert list update.
4. Post a valid what-if — all model forecasts, alert state, action text.
5. Post 999 units — HTTP 422 with the measured range; no extrapolation.

---

## 6. Headline numbers

| | |
|---|---|
| Log | 129 rows · 3 items · 11 observed days of a 14-day window (2026-11-26 → 2026-12-09) · 4 checks/day |
| Missing | 39 of 168 planned checks: 3 days with no visit (30 Nov, 1 Dec, 6 Dec = 36) + 3 midday checks (4 Dec) — absent, not invented |
| Refills | 26 events, 293 units; 1 inferred (+6, ITEM-B, 3 Dec), 25 written |
| Stockouts | 1 check at zero: ITEM-B, 28 Nov midday |
| Split | train through 5 Dec (93 rows), test 7–9 Dec (33 scored checks), no shuffling |
| **Linear Regression (best of three)** | MAE **2.73** · RMSE 3.86 · R² 0.69 |
| Decision Tree | MAE 2.76 · RMSE 3.68 · R² 0.72 |
| Random Forest | MAE 2.87 · RMSE 4.05 · R² 0.66 |
| **Persistence baseline** | MAE **2.58** · RMSE 3.94 · R² 0.68 |
| Difference | best model is **+0.15 units worse**; paired bootstrap 95% CI **[-0.71, +1.11]** (includes zero) |
| Low-stock threshold | 6 units (9/129 logged; 4/33 held-out) |
| Tests | **16 passing** (`pytest -q`): schema, gaps, split, metrics, artefacts, range guard, dashboard, converter, report/deck/compliance |

---

## 7. Reproduce everything

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
bash run_all.sh                     # validate → features → train → reports → tests
PYTHONPATH=src .venv/bin/python -m dsf.dashboard_app --host 0.0.0.0 --port 5000
```

`run_all.sh` validates the working log instead of regenerating it, and fails if the log
stops matching `config.GAP_DAYS`. `python -m dsf.generate_data` writes the *alternative*
seeded simulation to `data/raw/simulated_baseline_14days.csv`; it never overwrites the
working log.

---

## 8. Five-minute demo, in order

1. **Open the dashboard.** Point at the banner: *PSEUDONYMISED STORE LOG*. Say the shop
   and product names were removed on import and the mapping is not in the repo.
2. **Trajectories.** Find ITEM-B around 28 Nov — the only true stockout — then the refill
   that follows. Point at the longer gaps around 30 Nov–2 Dec and 6–7 Dec.
3. **Alerts.** Threshold 6 → 4 held-out alerts. Move the slider and show the KPI/list
   update.
4. **MAE table.** Linear 2.73, tree 2.76, forest 2.87, persistence 2.58. Say the sentence
   out loud: *the naive rule wins, and that is the finding.*
5. **Predictor.** Enter 5 units, `pre_morning`, predict → all three models side by side,
   alert state and action text. Then try 999 and show the 422 range guard.
6. **Report.** p.1 cover/provenance, p.8–9 comparison, p.10–12 dashboard, p.13 limits.
7. **Deck.** 15 slides; slide 10 for the selected model, slide 11 for the live demo.
8. **Handwritten notebook.** Show the scanned pages; explain one formula and one
   hand-drawn chart.

---

## 9. Limitations to say before anyone asks

- One shop, 11 observed days, 3 items, 33 scored test checks: evidence about the method,
  not a general forecasting claim.
- Three closed/missed days and three absent midday checks; left empty.
- One inferred refill (+6, ITEM-B, 3 Dec), marked; 25 refills were written.
- Only one stockout, so alert precision cannot be estimated; 6 units is a policy choice.
- No prices or margins: the alert cannot weigh lost sales against holding cost.
- Point forecasts only; the bootstrap covers sampling noise, not a new day.
- Random Forest overfits (train 1.76 vs test 2.87); all three models lose to persistence.
  That is a finding, not a bug.
- Scoring is limited to the stock/refill ranges measured in training; outside them the
  dashboard refuses (HTTP 422).

---

## 10. Evidence and GitHub actions left to the group

| Action | Where |
|---|---|
| Replace the instructor placeholder and confirm semester | `src/dsf/config.py`, then `make_reports` |
| Write/scan the 8–15-page handwritten notebook | `evidence/handwritten_notebook.pdf`; guide in `docs/HANDWRITTEN_NOTEBOOK_GUIDE.md` |
| Add log-sheet scans/photos and an anonymous collection note | `evidence/`; see `evidence/README.md` |
| Keep the consent slip, shop name, real product names and customer/staff photos private | never upload |
| Rename repo to `DSC293-14-ShelfStockForecast`, make it private, invite instructor | GitHub settings |
| Confirm each member's contributions | `CONTRIBUTIONS.md` |
| Practise the individual viva | `docs/VIVA_PREP.md` |
