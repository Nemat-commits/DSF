# Review: the supplied store log

**Verdict:** a genuine, usable shelf log with a clean five-column shape. Four issues
shaped the adoption: three days with no visit, one missing midday check, one refill
written only as “not sure how many”, and a shop/product identity that had to be
removed before anything entered the repository.

**Status: adopted.** `data/raw/shop_log_14days.csv` is this log, converted by
`python -m dsf.import_log <supplied file> --out data/raw/shop_log_14days.csv` with no
date shift. The report, slides, figures, models and dashboard were regenerated from it.

Decisions taken:

| Question | Decision |
|---|---|
| Shop closed 2026-11-30 and 2026-12-01 | Left empty; declared in `config.GAP_DAYS`, with the log's own note (“back after 2 days off”) as the reason |
| Visit missed 2026-12-06 | Left empty; declared in `config.GAP_DAYS` (“missed yesterday”, 7 Dec) |
| Midday checks missing on 2026-12-04 | Left absent for all three items (129 rows, not 132); disclosed in the report |
| ITEM-B count rose with no refill written (2026-12-03) | Inferred the minimum consistent refill, +6, and marked the note |
| Brand and shop names | Replaced by `ITEM-A/B/C`; shop and check-time columns dropped; mapping kept outside the repository |
| Low-stock threshold | 4 → **6 units** (evening median sell-down 3, refills start at median 7 left) |
| Model ranking | Reported as found: none of the three beats the persistence baseline |

---

## 1. Shape

| | Supplied file | Pipeline expects |
|---|---|---|
| Rows | 129 | 168 = 3 × 14 × 4 (39 absent) |
| Products | three real products | `ITEM-A/B/C` |
| Days | 11 observed inside a 14-day window, 26 Nov – 9 Dec 2026 | any |
| Checks/day | 4 (08:3x–09:2x, 12:3x–15:1x, 15:3x–17:0x, 20:0x–21:3x) | 4 slots |
| Slots | `pre_morning`, `post_midday`, `pre_evening`, `post_evening` | `post_morning`, not `post_midday` |
| Columns | `date, check_slot, check_time, store, product, shelf_count, refill_added, notes` | `date, item_code, slot, stock_count, restocked` |

Mapping applied in the cleaned file:

```
product      → ITEM-A / ITEM-B / ITEM-C   (egg trays, crisp packets, match boxes)
post_midday  → post_morning               (the same midday check, our slot name)
shelf_count  → stock_count
refill_added → restocked
notes        → note
check_time, store → dropped (the store column named the shop)
```

---

## 2. Defects — one inferred, the rest disclosed

### a) One row where the shelf count rose with no refill written (fixed)

On 2026-12-03, ITEM-B went from 19 to 25 at the pre-evening check while
`refill_added` was blank. The note says “brother refilled, not sure how many”. As
given, the row implies **negative sales** (−6), which the feature builder clips to
zero — the model would read that check as a flat, no-demand day.

The cleaned file sets `restocked = 6`, the minimum consistent with the counts, and
appends `refill inferred from count rise` to the note. This is a derived value, not an
observation. It is the only inferred number in the log; all other 25 refills were
written down.

### b) Three whole days with no rows (disclosed, not filled)

The shop was shut on 2026-11-30 and 2026-12-01 (“back after 2 days off” appears on
2 Dec) and the visit was missed on 2026-12-06 (“missed yesterday” appears on 7 Dec).
No counts exist for those days.

Filling them from memory would invent the very thing the model is meant to forecast,
so they are left empty and declared in `config.GAP_DAYS`. The consequence is honest
and visible: the next check after a gap covers two or three days of trade. The feature
builder therefore exposes `days_since_prev`, and rows that follow a gap are excluded
from the slot-demand averages they would otherwise inflate.

### c) One midday check missing on 2026-12-04 (disclosed, not filled)

All three items lack the post-midday check that day, so the day has three checks
instead of four and the log has 129 rows rather than 132 inside its observed days.
Left absent; the report states it and the validator warns about it.

### d) Real shop and product names (fixed)

The supplied file named the store and the three products. Those are item-level
commercial identifiers, so the import replaced them with codes and dropped the store
column. The mapping was printed to the terminal only and is not committed. No price,
supplier, customer or owner detail exists in the working log.

---

## 3. Warnings that are not errors

- **Only one stockout.** ITEM-B sits at 0 in 1 of 43 checks (2%). The alert feature
  still has a true positive to show, but its precision and recall cannot be estimated
  from one event. Say this plainly rather than quoting an alert accuracy.
- **The items are on different scales.** Median shelf counts run from 8 (ITEM-A) to
  19 (ITEM-B). A single global threshold is a demonstration rule; a per-item level
  would be better with more data.
- **The shelf rarely empties, so persistence is strong.** Between checks the count
  usually changes by only a few units. That makes “next count = current count” a hard
  benchmark, and it is the main finding in the model comparison.
- **Trade is concentrated in two checks.** The evening check sells a median of 3
  units, the midday check 2, pre-evening 1 and pre-morning 0. That is what makes
  slot-aware features plausible, even though they did not beat the baseline here.

---

## 4. Do the models work on it?

Chronological split: training through 5 Dec (93 rows, 8 observed days), test 7–9 Dec
(33 scored checks, 3 observed days). Trained on the cleaned file:

| Model | MAE | RMSE | R² | Train MAE |
|---|---:|---:|---:|---:|
| **Linear Regression** (best of the three) | **2.73** | 3.86 | 0.69 | 3.18 |
| Decision Tree (depth 5, leaf 4) | 2.76 | 3.68 | 0.72 | 2.62 |
| Random Forest (300, depth 8, leaf 2) | 2.87 | 4.05 | 0.66 | 1.76 |
| **Persistence baseline** | **2.58** | 3.94 | 0.68 | — |

- **No trained model beats “next check = this check”.** The best is 0.15 units worse.
  That is a legitimate, explainable result on 33 scored checks, not a bug to hide.
- **Random Forest overfits**: train MAE 1.76 against 2.87 on held-out days.
- **The tree leans mostly on the current count** (importance 0.84), which is exactly
  why the naive rule is hard to beat: the model's best predictor is the number the
  baseline repeats.
- The ranking should be read as a comparison of methods. With 33 test checks, a few
  tenths of a unit is inside the noise.

---

## 5. Provenance — why no date shift was applied

The log runs 26 November – 9 December 2026 and was supplied on 19 December 2026, so
the dates are in the past and consistent with a log kept over those days. There is no
reason to shift them, and shifting would only weaken the link between the file and the
shop's own record.

What still cannot be claimed is that the counts were collected by the author of this
repository: they were supplied. The reports therefore describe a **pseudonymised store
log**, not a personal field visit, and do not present photographs as evidence. Any
written permission from the shopkeeper stays with the original file.

---

## 6. Recommendation

Keep it as the working log. It supports the full pipeline—EDA, three models, a
chronological comparison, held-out forecasts, a dashboard and an alert demo—and its
defects are the interesting kind: real gaps, a real stockout, a real judgement call
about an unwritten refill. The honest conclusion, that the naive rule wins on this
sample, is stronger evidence of careful work than a tuned model that beats it by a
rounding error.
