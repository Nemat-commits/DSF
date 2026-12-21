# Data audit — supplied log vs. working log

This is the before/after evidence the DSC293 handbook asks for: counts, missing entries,
duplicates, invalid ranges, inconsistent categories and anomalies. The review of the
supplied file is in `DATA_REVIEW_store_log.md`; this page is the short audit table used in
the report (§5.1).

## 1. Shape

| Item | Supplied log | Working log | Why |
|---|---:|---:|---|
| Data rows | 129 | 129 | no row invented or dropped |
| Columns | 8 (`date, check_slot, check_time, store, product, shelf_count, refill_added, notes`) | 6 (`date, item_code, slot, stock_count, restocked, note`) | identity and check-time removed; names mapped |
| Items | 3 real products | 3 anonymous codes | brand removal |
| Calendar days | 14 (26 Nov – 9 Dec 2026) | 14 | same window |
| Observed days | 11 | 11 | 3 days closed/missed |
| Planned grid | 168 = 3 × 14 × 4 | 168 | same design |
| Absent checks | 39 | 39 | 36 whole-day + 3 midday |
| Scorable rows | — | 126 | 3 final checks have no successor |

## 2. Checks performed

| Check | Result | Action |
|---|---|---|
| Missing required column | 0 | schema enforced by `dsf.validate_log` |
| Invalid / unparseable date | 0 | dates normalised; a bad row raises |
| Unknown slot | 0 | four canonical slots after `post_midday → post_morning` |
| Unknown item code | 0 | three codes after mapping |
| Duplicate `(date, item_code, slot)` | 0 | none removed |
| Negative `stock_count` / `restocked` | 0 / 0 | none removed |
| Non-integer count | 0 | counts rounded only if numeric |
| Zero `stock_count` | 1 | kept: ITEM-B, 2026-11-28 midday, note “empty” |
| Refill event | 26 events, 293 units | 25 written, 1 inferred |
| Final check with no next row | 3 | excluded from the target, not filled |
| Closed/missed whole days | 3 (`2026-11-30`, `2026-12-01`, `2026-12-06`) | declared in `config.GAP_DAYS`; left empty |
| Missing midday checks | 3 (`2026-12-04`, one per item) | left absent; validator warns |
| Inferred refill | 1 (`2026-12-03`, ITEM-B, +6) | minimum consistent with 19 → 25; note marks it |

Command that reproduces the audit:

```bash
PYTHONPATH=src .venv/bin/python -m dsf.validate_log
PYTHONPATH=src .venv/bin/python -m dsf.features
```

The validator exits non-zero if a required column is missing, a count is negative, a
duplicate check exists, a slot is unknown, or a gap is not declared in `GAP_DAYS`.

## 3. Transformations

1. `shelf_count → stock_count`, `refill_added → restocked`, `notes → note`.
2. `post_midday → post_morning` (the same midday check, the name the models use).
3. `store` and `check_time` dropped; product names mapped to `ITEM-A/B/C`; the mapping is
   not stored in the repository.
4. Rows sorted by item, date and the real slot order (`pre_morning`, `post_morning`,
   `pre_evening`, `post_evening`), not alphabetically.
5. `remaining_count` built as the next observed `stock_count` for the same item; the last
   row per item is left unscored.
6. No imputation, interpolation, date shift or synthetic row. The optional seeded
   simulation is a separate file and never the working log.

## 4. Why the gaps are not filled

The shop was shut on 30 November and 1 December (“back after 2 days off” on 2 December)
and the visit was missed on 6 December (“missed yesterday” on 7 December). A filled row
would be an invented observation, which the handbook explicitly forbids. Instead:

- the validator names the gap and accepts it only because `config.GAP_DAYS` declares it;
- `days_since_prev` tells the model the interval was longer than one day;
- rows after a gap are excluded from the slot-demand averages they would otherwise
  inflate;
- the report and dashboard state the gap next to the numbers.

## 5. Privacy audit

- No shop name, product name, brand, price, supplier, customer, staff member, phone
  number or address is present in `data/raw/shop_log_14days.csv`.
- The original named CSV and the permission slip are outside the repository.
- `evidence/` is for scans that have been checked for personal/commercial detail; the
  consent slip must not be uploaded.
- Search used for the final check:

```bash
grep -riE "azan|lays|match box|egg tray" data/ src/ outputs/ docs/ README.md
```

It returns only documentation that explains the mapping, not raw records. (The working
log uses ITEM-A/B/C.)
