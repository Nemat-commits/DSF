# Viva preparation — questions the group should be able to answer

The handbook requires each member to explain the work individually. These are the
questions an examiner is most likely to ask, with the short answer and the file/number
that backs it. Practice saying the answer without reading.

## Everybody

1. **What is the decision question?**
   How many units will remain on the shelf at the next check, and does that fall below
   the six-unit alert level? (Report §1.4, slide 2, dashboard header.)
2. **Is the data real?**
   Yes — a hand-kept log from one neighbourhood general store, 26 Nov – 9 Dec 2026,
   129 checks. It was pseudonymised on import; the original named file is not in the
   repository. (`data/raw/README.md`, `docs/DATA_REVIEW_store_log.md`.)
3. **Which numbers are missing?**
   39 of 168 planned checks: 3 whole days (30 Nov, 1 Dec, 6 Dec) and 3 midday checks on
   4 Dec. They are declared, not filled. (`config.GAP_DAYS`, `docs/DATA_AUDIT.md`.)
4. **Why is there an inferred refill?**
   On 3 Dec the ITEM-B count rose 19 → 25 with a blank refill and the note “brother
   refilled, not sure how many”. The file uses +6, the minimum consistent value, and
   marks the note. It is the only inferred number. (`data/raw/README.md`.)
5. **How many models and what is the baseline?**
   Linear Regression, Decision Tree, Random Forest; persistence (“next count = this
   count”) is the baseline. (`src/dsf/train.py`, `outputs/models/metrics.json`.)
6. **What is the split?**
   Chronological: train through 5 Dec (93 rows), test 7–9 Dec (33 scored checks), no
   shuffling. (`metrics.json → split`.)
7. **What is the headline result?**
   Linear Regression is the best trained model at 2.73 units MAE, but persistence is
   lower at 2.58. No trained model beats the naive rule. The bootstrap interval for the
   difference is [−0.71, +1.11], so the winner is not reliably established.
8. **What is the low-stock threshold and is it learned?**
   Six units, chosen from the evening sell-down (median 3) and refill behaviour. It is a
   policy choice, not a learned parameter. It flags 9/129 logged and 4/33 held-out checks.
9. **What does the dashboard do?**
   Five charts, four KPI cards, model selector, threshold slider, model comparison, a
   what-if predictor and a limitations/privacy panel. It refuses inputs outside the
   training ranges with HTTP 422. (`src/dsf/dashboard_app.py`, `dashboard/templates/index.html`.)
10. **What are the limitations?**
    One shop, 11 observed days, 3 items, 33 test checks; gaps; observer error; one
    stockout; no prices/margins; point forecasts only; convenience sample. (Report §11,
    slide 13.)

## Nemat Ullah — collection and data governance

- Walk through the original eight columns and the six-column working file; explain each
  rename and why `store`/`check_time` were dropped.
- Show the validator output and explain the two warnings (whole days and midday checks).
- Explain why the gap is a longer interval, not a zero-sales day, and how
  `days_since_prev` handles it.
- Explain consent: what was asked, what was promised, where the slip is, why it is not in
  the repository, and what happens on withdrawal.
- Show `evidence/README.md` and say which scans you will add; never show the consent slip.

## Saud Akbar Khan — features, models and evaluation

- Draw the target: for each item, the next row's `stock_count`; the last row has no
  successor and is unscored (129 → 126 scorable).
- Explain leakage prevention: chronological split, causal features, encoder fitted inside
  the pipeline on training rows, test scored once.
- Explain MAE vs RMSE vs R² and why MAE is the decision metric.
- Explain why persistence is strong: most of the next count is already on the shelf; with
  93 training rows the correction is noisy.
- Explain the Random Forest overfit (train 1.76 vs test 2.87) and the tree's instability.
- Explain the bootstrap: paired resampling of the 33 checks, 2,000 draws, 95% interval;
  it covers sampling noise, not a new shop or a new season.
- Be ready to say “the model loses, and that is the finding” without defensiveness.

## Muhammad Waleed — dashboard and reporting

- Start the app with the documented command; point at the provenance banner and the
  project-overview panel.
- Change the model and threshold; show the chart, KPIs and alert list update.
- Read the comparison table: 2.73 / 2.76 / 2.87 / 2.58, with persistence best.
- Post a valid what-if, then 999 units and show the 422 range guard.
- Point at the action text and the limitations panel; explain that the model is a prompt
  for a physical count, not an ordering system.
- Show the report structure: 12 sections, 14 pages + appendix, nine analytical figures
  and two dashboard screenshots; the deck is 15 slides in the handbook order.
- Explain reproducibility: `bash run_all.sh` validates, builds features, trains, rebuilds
  every document and runs the tests.

## Questions that can expose a weak answer

| Question | Do **not** say | Say instead |
|---|---|---|
| “Did your model beat the baseline?” | “Yes, R² is 0.69.” | “No. Persistence is 2.58 MAE; the best model is 2.73. R² is not the decision metric.” |
| “Did you fill the closed days?” | “We estimated them.” | “No. They are absent and declared; the gap is visible as a longer interval.” |
| “Is six units optimal?” | “The model learned it.” | “It is a documented policy choice; per-item thresholds are future work.” |
| “Can it order stock automatically?” | “Yes.” | “No. It prompts a human count; there are no prices, margins or lead times.” |
| “Is the data synthetic?” | “It is simulated.” | “The reported data are real and pseudonymised; the simulation is a separate optional baseline.” |
| “Who did what?” | Improvise | Use `CONTRIBUTIONS.md`; each member explains their own area. |
