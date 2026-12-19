# Raw data

## Working log — `shop_log_14days.csv`

| Field | Type | Meaning |
|---|---|---|
| `date` | ISO date | day of the check, 2026-11-07 → 2026-11-20 |
| `item_code` | category | `ITEM-A` / `ITEM-B` / `ITEM-C` (tea, biscuits, noodles — generic) |
| `slot` | category | `pre_morning`, `post_morning`, `pre_evening`, `post_evening` |
| `stock_count` | int | sellable units visible on the customer-facing shelf at that check |
| `restocked` | int | units added to the shelf since the previous check of that item |
| `note` | text | observer notes ("stockout", "rain", "refill inferred…") — ignored by the models |

165 rows = 3 items × 14 days × 4 checks, minus one midday check
(2026-11-09, 13:xx) that is absent from the supplied file. It was left absent
rather than invented.

### Provenance

A **written 14-day scenario dataset**, supplied for this exercise and anonymised
in `src/dsf/import_log.py`:

- product names and the shop name replaced by `ITEM-A/B/C`; shop column dropped;
- slots renamed to the four the models use (`post_midday` → `post_morning`);
- dates moved back 42 days, preserving weekday alignment (the supplied dates were
  in the future);
- three refills noted only as "unknown" reconstructed from the counts
  (+8, +11, +9 units) and flagged in `note`.

It is **not** a record of a real shop. No visit, interview, photograph or consent
is claimed, and no price, brand, supplier or identity is stored. See
`docs/DATA_REVIEW_supplied_scenario.md` for the full review, and
`docs/FIELD_VISIT_SCRIPT.md` for how a genuine consented log is collected.

## `simulated_baseline_14days.csv`

The alternative seeded simulation (168 rows, seed `20261124`), produced only by
`python -m dsf.generate_data`. Kept so the synthetic baseline is reproducible; it
is never the working log.

## `field_log_template.csv`

Header-only five-column sheet for a genuine consented collection.
