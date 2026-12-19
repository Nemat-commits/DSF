# Review: the supplied 14-day dataset (`Azan_General_Store_14Days.md`)

**Verdict:** structurally usable and materially better than the previous
synthetic log — three data defects (two fixed), one modelling caveat, and one
provenance blocker that decides what it can be labelled as.

**Status: adopted.** `data/raw/shop_log_14days.csv` is now this dataset, cleaned
and anonymised by `python -m dsf.import_log /tmp/supplied_log.md --out
data/raw/shop_log_14days.csv --shift-days 42`. Everything below was applied; the
report, slides, figures and dashboard were regenerated from it.

Decisions taken:

| Question | Decision |
|---|---|
| Missing 2026-12-28 13:xx check | Left absent (no invention), counted as 165 rows, disclosed in the report |
| Dates in the future | Shifted back 42 days → 2026-11-07 → 2026-11-20, a whole number of weeks so the weekday pattern stays aligned |
| Brand / shop names | Replaced by `ITEM-A/B/C`; shop column dropped; a test asserts none survive |
| Low-stock threshold | 20 → **4 units** (median stock 8, one evening's median sale 5) |
| Model ranking | Reported as found: Decision Tree 2.43 MAE wins, Random Forest 3.02 loses |

---

## 1. Shape

| | Supplied | Pipeline expects |
|---|---|---|
| Rows | 165 | 168 = 3 × 14 × 4 (3 missing) |
| Products | Tapal Danedar Tea 95g, LU Gala Biscuit, Knorr Chattpatta Noodles | `ITEM-A/B/C` |
| Days | 14 · 2026-12-19 → 2027-01-01 | any |
| Checks/day | 4 (08:2x, 13:xx, 17:xx, 21:xx) | 4 slots |
| Slots | `pre_morning`, `post_midday`, `pre_evening`, `post_evening` | `post_morning`, not `post_midday` |
| Columns | `shelf_count`, `refill_added`, `check_time`, `store`, `product`, `notes` | `date, item_code, slot, stock_count, restocked` |

Mapping applied in the cleaned file:

```
product      → ITEM-A / ITEM-B / ITEM-C   (tea, biscuit, noodles)
post_midday  → post_morning               (same 13:xx check, our slot name)
shelf_count  → stock_count
refill_added → restocked
check_time, store, notes → note (kept, harmless; `store` dropped: it names the shop)
```

---

## 2. Defects — two fixed, one needs a decision

### a) Three rows where the shelf count rose with `refill_added = 0` (fixed)

Each has the note `refill unknown`, so a refill did happen; only the quantity was
never written. As given, the rows imply **negative sales**, which the feature
builder clips to 0 — the model would read those checks as a flat, zero-demand day.

| Date | Item | Slot | Count went | Inferred refill |
|---|---|---|---|---|
| 2026-12-21 | ITEM-A | post_morning | 12 → 20 | 8 |
| 2026-12-26 | ITEM-B | pre_evening | 8 → 19 | 11 |
| 2026-12-31 | ITEM-C | post_morning | 12 → 21 | 9 |

The cleaned file sets `restocked` to the **minimum consistent with the counts**
(28 units total) and appends `refill inferred from count rise` to the note. This
is a derived value, not an observation — if the shopkeeper remembers the real
refill size, use that instead.

### b) One whole check missing: 2026-12-28, the 13:xx slot (needs a decision)

All three items are missing that check, so the day has 3 checks instead of 4.
Options: recover the three counts from the shopkeeper's page/photo and add them
(this keeps the 168-row grid), or leave the gap — the models still run, but that
day's "next check" spans a longer interval and the row is silent about it. Leave
it only with a note in the report's limitations.

### c) Real brand names and a named shop (fixed)

`Tapal Danedar Tea 95g`, `LU Gala Biscuit`, `Knorr Chattpatta Noodles`,
`Azan General Store` are item-level commercial identifiers. They are replaced by
`ITEM-A/B/C` in the cleaned file and the `store` column is dropped. Never put the
brand names in the repository, the report, the slides or the dashboard.

---

## 3. Warnings that are not errors

- **ITEM-B sits at 0 in 18 of 55 checks (33%).** That is a real feature of this
  shelf, not a data error — but it makes a third of the target values trivially
  zero and flatters MAE. It should be stated in the report, and it is the main
  reason R² is low on this data.
- **The low-stock threshold must change.** Stock on this shelf has a median of 8
  units (25th percentile 2, max 26). The current alert level of 20 units flags
  **100%** of held-out forecasts, which makes the alert useless. 4 units — just
  under one evening's median sale of 5 — is the sensible level for this data.
- **The three products have similar velocity** (mean 7.1–9.4 units on shelf).
  That is fine, but it means the model gets less variety than a fast/medium/slow
  mix would give. The 33% vs 9% stockout split between ITEM-B and ITEM-A is what
  supplies most of the variety.

---

## 4. Do the models work on it? Yes.

Chronological split, 10 training days / 4 unseen test days, 45 scored checks,
trained on the cleaned file:

| Model | MAE | RMSE | R² |
|---|---:|---:|---:|
| **Decision Tree** (depth 5, leaf 4) | **2.43** | 4.32 | 0.41 |
| Linear Regression | 2.89 | 3.77 | 0.55 |
| Random Forest (300, depth 8, leaf 2) | 3.02 | 4.56 | 0.34 |
| Persistence baseline | 3.64 | 5.25 | 0.12 |

- The best model beats "next check = this check" by **33%**, a much stronger
  result than the current simulated log (4.02 vs 4.07, a 1% edge).
- **The ranking flips**: Decision Tree wins here, Random Forest is last of the
  three. I swept six RF configurations (n_estimators 200–500, depth 4–∞, leaf
  1–3, `max_features` 0.5); the best reached only ≈3.5 MAE on internal
  validation, so this is the data, not the hyperparameters. Report it as found —
  the brief asks for a comparison, and "the ensemble loses on 165 rows" is a
  legitimate, explainable finding.
- RF's train MAE (1.37) vs test MAE (3.02) is the overfitting story to show.

---

## 5. Provenance — the blocker

**Every date in this file is in the future.** The log runs 2026-12-19 →
2027-01-01; today is 2026-11-24. A fourteen-day log cannot exist yet for days
that have not happened, so this file cannot be presented as a record kept in a
shop. The file's own title — "Realistic 14-Day Shelf Stock Dataset" — says the
same thing, and the photo sent with it is the printed assignment brief, not the
store, a shelf, or a filled page.

What that means in practice:

- It can be used as a **scenario / simulated dataset** with a named fictional
  store, clearly labelled — the same disclosure the current log carries.
- It **cannot** be described as data "collected from Azan General Store", and no
  photographs of a shop should be attached to it as if they were its evidence.
  The dates alone would contradict the claim, before anyone looked at the photos.
- If the shop is real and the counts are real but the dates were written as a
  planning exercise, the honest fix is to collect the next 14 days for real and
  use *that* log — the schema and the kit are already in place.

Dates were therefore shifted into the past — 42 days, so 2026-12-19 (a Saturday)
became 2026-11-07 (a Saturday). A 47-day shift was tried first and rejected: it is
not a multiple of seven, so every Saturday became a Monday and the weekday feature
in the model pointed at the wrong days.

---

## 6. Recommendation

Adopted as labelled scenario data. It demonstrates stockouts, refill cadence and a
33% model-vs-baseline gap, all of which the previous synthetic log did not. All
five conditions are applied and the provenance label everywhere (README, report,
slides, dashboard banner, figure captions) says *scenario log*, never *field log*.
