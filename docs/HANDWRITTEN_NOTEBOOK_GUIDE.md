# Handwritten notebook guide — 12 pages

The DSC293 handbook requires a **separate handwritten project notebook of 8–15 clearly
written pages, scanned to PDF**. It must be your own understanding, not a printout of the
report or the source code. The generated `outputs/reports/study_notes_facsimile.pdf`
is a **study aid only** and must not be submitted as the handwritten notebook.

Write the pages by hand, number them, sign the front page, and scan them in order to:

```
evidence/handwritten_notebook.pdf
```

Use the project's real numbers (they are repeated below). Do not copy whole paragraphs
from the report; draw, label and explain in your own words.

## Page 1 — Title and problem

- Course, project title, group names + registration numbers, date, your signature.
- Problem in three sentences: a shop cannot see the sell-down between looks; the shelf
  can empty before the next refill; the useful question is the next count.
- Decision question: *how many units will remain at the next check, and is that below
  six units?*
- Expected user: the shopkeeper or duty staff.

## Page 2 — Objective, scope and data sources

- Objective: estimate the next count; compare three models + baseline; build a
  dashboard; report honestly.
- Scope: one shop, 3 anonymous items, 4 checks/day, 14-day window, 129 observed checks.
- Data source: hand-kept shelf log, 26 Nov – 9 Dec 2026, pseudonymised on import.
- What is **not** included: prices, supplier, customers, photos, shop identity.
- Gap note: 30 Nov and 1 Dec closed, 6 Dec missed; 3 midday checks on 4 Dec absent.

## Page 3 — Variables, target and collection rules

Draw the table by hand:

| field | meaning |
|---|---|
| date | day of the check |
| item_code | ITEM-A/B/C |
| slot | pre_morning / post_morning / pre_evening / post_evening |
| stock_count | visible units on the display shelf |
| restocked | units added since the previous check |
| note | observer note (not a model feature) |

- Target: the same item's `stock_count` at the **next** check.
- Collection rules: display shelf only; write 0 not blank; never fill a missed check from
  memory; unknown refill = 0 + “refill unknown”.
- One inferred refill: 3 Dec, ITEM-B, 19 → 25, +6 minimum consistent; marked.

## Page 4 — Cleaning and preparation

- 129 rows kept; 168 planned; 39 absent (36 whole-day + 3 midday).
- 0 duplicates, 0 negative counts, 0 invalid slots/dates, 1 true zero count.
- Renames: `shelf_count → stock_count`, `refill_added → restocked`, `notes → note`,
  `post_midday → post_morning`.
- Removed: shop column, check-time column, product names → codes.
- No imputation, no interpolation, no synthetic rows.
- Why the gaps are honest: an invented row would make the next interval look shorter.

## Page 5 — EDA findings (hand-drawn)

Draw two rough plots:

1. **Sawtooth**: stock falls through the day, jumps up at a refill; three items on
   separate axes is fine. Label “units” and “date”.
2. **Box plot by slot**: post_morning and post_evening sell; pre_morning and pre_evening
   are mostly flat. Label the medians (evening ≈ 3 units).

Write two findings: refills cluster when the shelf is low; shelf sizes differ (medians
8–19 units), so one alert level is a compromise. Write one thing the plots do **not**
prove: they do not show that refills were optimal or that a fuller shelf would sell more.

## Page 6 — Feature engineering and split

- Features: current stock, restock, day/slot indices, weekend, previous sales, 3-check
  rolling mean, checks since restock, interval length `days_since_prev`, next slot,
  next-is-sale, next-weekend, causal demand/refill expectations.
- Split: chronological, train to 5 Dec (93 rows), test 7–9 Dec (33 scored).
- Why no shuffle: shuffling puts future rows in training → leakage.
- Why gap rows are excluded from slot averages: a 3-day interval is not one evening.
- Encoder fitted on training rows only.

## Page 7 — The three models (short explanation each)

- **Linear Regression:** fits a weighted sum of the features; simple, fast, interpretable;
  cannot represent sharp thresholds unless they are engineered.
- **Decision Tree:** splits the data on feature thresholds; easy to draw; can overfit a
  small noisy sample.
- **Random Forest:** averages many trees to reduce variance; stronger non-linear
  benchmark; slower and less interpretable; overfits here (train 1.76 vs test 2.87).
- **Persistence baseline:** next count = current count. It is the shopkeeper's existing
  rule and the benchmark every model must beat.

## Page 8 — Evaluation formulas and the comparison

Write the formulas:

- MAE = (1/n) Σ |yᵢ − ŷᵢ|
- RMSE = √[(1/n) Σ (yᵢ − ŷᵢ)²]
- R² = 1 − SS_res / SS_tot

Copy the real table:

| model | MAE | RMSE | R² |
|---|---:|---:|---:|
| Linear Regression | 2.73 | 3.86 | 0.69 |
| Decision Tree | 2.76 | 3.68 | 0.72 |
| Random Forest | 2.87 | 4.05 | 0.66 |
| Persistence | 2.58 | 3.94 | 0.68 |

Write: MAE is primary because the user thinks in units. The best trained model is 0.15
units **worse** than persistence; the bootstrap interval [−0.71, +1.11] includes zero.
Do not claim a model won.

## Page 9 — Error analysis

- Largest misses: refill/stockout transitions (e.g. ITEM-B 8 Dec: count 14 → actual 29,
  forecast 16.2; error 12.8).
- The model sees the count before the event, not the event.
- Residuals are centred near zero with a right tail; no single catastrophe.
- Consequence: every alert needs a physical count.

## Page 10 — Hand-drawn dashboard wireframe

Draw a browser frame with:

- header: project title + “pseudonymised store log” badge;
- four KPI cards: MAE, observations, items/days, alerts;
- left: trajectory chart (solid observed, dashed forecast, grey actual, shaded low-stock
  band), then data views and model comparison table;
- right: low-stock alert panel with threshold slider, predictor form, action text;
- footer: limitations + privacy notice.

Label the model selector and threshold slider. Write one sentence: the selector changes
the forecast and alerts; the predictor refuses inputs outside training ranges.

## Page 11 — Selected model, decision and limitations

- Selected **operational rule**: persistence (2.58 MAE), because it is best and simplest.
- Best trained model: Linear Regression (2.73), kept as a cross-check.
- Threshold: 6 units, a policy choice; not learned.
- Practical action: above 6 → normal schedule; below 6 → check/refill before the next
  sale period; confirm with a count.
- Limitations: one shop, 11 days, 3 items, 33 checks; gaps; observer error; one stockout;
  no prices/margins; point forecasts only; convenience sample.
- Ethics: anonymous counts, consent, raw log/slip private, no automatic ordering.

## Page 12 — Conclusion and individual reflection

- What you learned technically (chronological evaluation, leakage, MAE, why a baseline
  can win).
- What you learned about evidence (report the losing model; do not tune to 33 checks).
- What you would do next (4–6 weeks, per-item thresholds, record alert outcomes, price
  band).
- Your own contribution and what you can defend in the viva (use `CONTRIBUTIONS.md`).
- Sign and date the page.

## Before you scan

- 8–15 pages, legible, numbered, no printouts.
- Your own handwriting and diagrams; consistent with the actual numbers.
- Scan at 200–300 dpi, black-and-white or greyscale, pages in order.
- Save as `evidence/handwritten_notebook.pdf`; do not upload the generated facsimile as
  the notebook.
