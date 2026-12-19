# Raw data

## Working log — `shop_log_14days.csv`

The single file the whole pipeline reads. It is a real store log, pseudonymised on
import; the original file with shop and product names is **not** in this repository.

| Field | Type | Meaning |
|---|---|---|
| `date` | ISO date | day of the check, 2026-11-26 → 2026-12-09 (14-day window, 11 observed days) |
| `item_code` | category | `ITEM-A` / `ITEM-B` / `ITEM-C` — egg trays, crisp packets, match boxes (category only, no brand or price) |
| `slot` | category | `pre_morning`, `post_morning`, `pre_evening`, `post_evening` |
| `stock_count` | int | sellable units visible on the customer-facing shelf at that check |
| `restocked` | int | units added to the shelf since the previous check of that item |
| `note` | text | the observer's own words ("back stock", "empty", "party order 12 packs", "missed yesterday") — ignored by the models |

**129 rows** = 3 items × 11 observed days × 4 checks (132), minus the three midday
checks on 2026-12-04 that were never recorded. Three further calendar days carry no
rows at all — 2026-11-30, 2026-12-01 and 2026-12-06 — because the shop was closed and
the visit was missed, as the log's own notes say ("back after 2 days off",
"missed yesterday"). They are declared in `src/dsf/config.py` (`GAP_DAYS`) and left
empty; no count was invented to fill them.

### Provenance

A real log kept in one neighbourhood general store between **26 November and
9 December 2026** and supplied for this project. The conversion
(`python -m dsf.import_log`) applied four changes:

- `post_midday` checks renamed to `post_morning` (same midday check, the slot name the
  models use);
- `shelf_count` → `stock_count`, `refill_added` → `restocked`, `notes` → `note`;
- the shop column and the check-time column dropped;
- product names replaced by `ITEM-A/B/C` in order of first appearance:
  `ITEM-A` = egg trays (30-count), `ITEM-B` = crisp packets, `ITEM-C` = match boxes.
  The mapping from real product names to codes is **not** stored here, and neither is
  the shop name.

No date shift was needed: the log is in the past relative to the submission. Nothing
about prices, brands, suppliers or customers is recorded.

### One inferred refill

On **2026-12-03** the ITEM-B shelf count rose from 19 to 25 while `refill_added` was
blank, and the note says "brother refilled, not sure how many". The importer sets
`restocked = 6`, the smallest value consistent with the two counts, and appends
`refill inferred from count rise` to the note. That is a derived number, not an
observation: if the shopkeeper ever remembers the real quantity, replace it.

### What the log shows

| | ITEM-A | ITEM-B | ITEM-C |
|---|---:|---:|---:|
| rows | 43 | 43 | 43 |
| median shelf count | 8 | 19 | 15 |
| zero-count checks | 0 | 1 | 0 |
| refills recorded | 8 | 10 | 8 |
| units put on the shelf | 72 | 136 | 85 |

The single stockout is ITEM-B on 2026-11-28, midday, where the note reads "empty".
The evening check sells a median of 3 units and the pre-morning check usually records
0 — trade happens during the two sale periods, not at the before-trade checks. These
facts drive the 6-unit alert level and the EDA in the report.

## `simulated_baseline_14days.csv`

The alternative seeded simulation (168 rows, seed `20261124`), produced only by
`python -m dsf.generate_data`. Kept so the synthetic baseline is reproducible; it is
never the working log.

## `field_log_template.csv`

Header-only five-column sheet for collecting a log in another shop, with the protocol
in `docs/DATA_COLLECTION_PROTOCOL.md` and the printable version in
`outputs/reports/field_log_blank_template.pdf`.
