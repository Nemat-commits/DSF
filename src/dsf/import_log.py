"""Convert a hand-kept log into the five columns the models read.

You do not need to change how you write the log. Keep your own columns — date,
check slot, time, product name, count, refill, notes — in a CSV, an Excel export
or a pasted markdown table, and this command reshapes it::

    PYTHONPATH=src .venv/bin/python -m dsf.import_log my_log.md \\
        --out data/raw/shop_log_14days.csv --shift-days -47

What it does
------------
* finds the columns by name (``shelf_count``/``stock_count``/``count`` all work,
  and so do ``refill_added``/``restocked``/``refill``);
* renames slots to the four the models know
  (``post_midday``/``midday``/``afternoon`` → ``post_morning``, and so on);
* replaces product names with ``ITEM-A``, ``ITEM-B``, ``ITEM-C`` in the order
  they first appear, so no brand or shop name ever reaches the repository —
  the mapping is printed to your terminal only;
* fills a refill that was never written when the shelf count clearly rose, and
  marks those rows ``refill inferred from count rise`` in the note column;
* optionally shifts every date by a whole number of days;
* runs the same checks as ``dsf.validate_log`` and prints what is left to fix.

Anything it has to guess is printed. Nothing is written silently.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

from .config import RAW_DIR, SLOTS
from .dataset import normalise, text_summary, validate, warnings

# Column aliases, in priority order.
ALIASES = {
    "date": ("date", "day", "check_date"),
    "slot": ("slot", "check_slot", "period", "check", "time_slot"),
    "item": ("item_code", "product", "item", "sku", "product_name"),
    "count": ("stock_count", "shelf_count", "count", "stock", "units", "qty"),
    "restocked": ("restocked", "refill_added", "refill", "restock", "added",
                  "refilled"),
    "note": ("note", "notes", "comment", "remarks"),
    "time": ("check_time", "time", "clock"),
    "shop": ("store", "shop", "shop_name", "outlet"),
}

SLOT_ALIASES = {
    "pre_morning": "pre_morning", "premorning": "pre_morning",
    "before_morning": "pre_morning", "opening": "pre_morning",
    "morning_open": "pre_morning", "morning": "pre_morning",
    "post_morning": "post_morning", "post_midday": "post_morning",
    "midday": "post_morning", "afternoon": "post_morning",
    "after_morning": "post_morning", "noon": "post_morning",
    "pre_evening": "pre_evening", "before_evening": "pre_evening",
    "evening_open": "pre_evening",
    "post_evening": "post_evening", "evening": "post_evening",
    "closing": "post_evening", "after_evening": "post_evening",
    "night": "post_evening", "close": "post_evening",
}


def _read_table(path: Path) -> pd.DataFrame:
    """Read a CSV, or a markdown/pipe table pasted into a text file."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in {".csv", ".tsv"}:
        sep = "\t" if path.suffix.lower() == ".tsv" else ","
        return pd.read_csv(path, sep=sep, comment="#")

    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip().strip("`").strip() for c in line.strip("|").split("|")]
        if all(set(c) <= set("-: ") for c in cells):      # markdown separator row
            continue
        rows.append(cells)
    if len(rows) < 2:
        raise ValueError(f"No table found in {path}. Expected a CSV or a markdown "
                         "table with a header row.")
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    return pd.DataFrame(rows[1:], columns=rows[0])


def _pick_columns(df: pd.DataFrame) -> dict[str, str]:
    """Map canonical field names to whatever the file actually calls them."""
    lowered = {c: re.sub(r"[^a-z0-9]+", "_", str(c).lower()).strip("_")
               for c in df.columns}
    found: dict[str, str] = {}
    for field, names in ALIASES.items():
        for name in names:
            for original, clean in lowered.items():
                if clean == name and original not in found.values():
                    found[field] = original
                    break
            if field in found:
                break
    missing = [f for f in ("date", "slot", "item", "count") if f not in found]
    if missing:
        raise ValueError(
            "Could not find these columns: " + ", ".join(missing)
            + ". Rename them to " + ", ".join(ALIASES[f][0] for f in missing)
            + f". Columns seen: {', '.join(map(str, df.columns))}"
        )
    return found


def _slot(value: str) -> str:
    key = re.sub(r"[^a-z]+", "_", str(value).lower()).strip("_")
    if key in SLOT_ALIASES:
        return SLOT_ALIASES[key]
    raise ValueError(f"Unknown slot {value!r}. Use one of: {', '.join(SLOTS)} "
                     "(or a spelling this tool knows: midday, evening, closing…)")


def convert(path: Path, shift_days: int = 0, mapping: dict[str, str] | None = None
            ) -> tuple[pd.DataFrame, dict[str, str]]:
    """Return the tidy log plus the product→code mapping that was used."""
    raw = _read_table(path)
    cols = _pick_columns(raw)

    frame = pd.DataFrame({
        "date": pd.to_datetime(raw[cols["date"]], errors="coerce"),
        "slot": raw[cols["slot"]].map(_slot),
        "item": raw[cols["item"]].astype(str).str.strip(),
        "stock_count": pd.to_numeric(raw[cols["count"]], errors="coerce"),
        "restocked": (pd.to_numeric(raw[cols["restocked"]], errors="coerce").fillna(0)
                      if "restocked" in cols else 0),
    })
    if "note" in cols:
        frame["note"] = raw[cols["note"]].fillna("").astype(str).str.strip()
    else:
        frame["note"] = ""

    mapping = dict(mapping or {})
    for product in frame["item"].drop_duplicates():
        if product not in mapping:
            mapping[product] = f"ITEM-{chr(ord('A') + len(mapping))}"
    frame["item_code"] = frame["item"].map(mapping)

    if shift_days:
        frame["date"] = frame["date"] - pd.Timedelta(days=shift_days)

    log = normalise(frame[["date", "item_code", "slot", "stock_count", "restocked",
                           "note"]])

    # A count that rose by more than the recorded refill can only mean a refill
    # went unrecorded. Use the smallest value consistent with the counts.
    rank = {slot: i for i, slot in enumerate(SLOTS)}
    log["gap_units"] = 0
    log["slot_rank"] = log["slot"].map(rank).astype(int)
    log = log.sort_values(["item_code", "date", "slot_rank"]).reset_index(drop=True)
    prev = log.groupby("item_code")["stock_count"].shift(1)
    gap = (log["stock_count"] - (prev + log["restocked"])).clip(lower=0).fillna(0)
    log["gap_units"] = gap.astype(int)
    log["restocked"] = log["restocked"] + log["gap_units"]

    inferred = log[log["gap_units"] > 0].copy()
    if not inferred.empty:
        log.loc[log["gap_units"] > 0, "note"] = (
            log.loc[log["gap_units"] > 0, "note"].str.rstrip("; ")
            + "; refill inferred from count rise").str.strip("; ")
        print(f"Inferred a refill on {len(inferred)} row(s) where the count rose "
              "but no refill was written:")
        for row in inferred.itertuples(index=False):
            print(f"  {row.date.date()}  {row.item_code:8s} {row.slot:13s} "
                  f"at least +{row.gap_units} units, count now {row.stock_count}")

    log = log.drop(columns=["slot_rank", "gap_units"])
    return log, mapping


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", help="CSV, TSV, Excel-exported CSV or markdown table")
    parser.add_argument("--out", default=str(RAW_DIR / "shop_log_14days.csv"),
                        help="where to write the tidy five-column CSV")
    parser.add_argument("--shift-days", type=int, default=0,
                        help="move every date earlier by this many days")
    parser.add_argument("--map", action="append", default=[], metavar="CODE=PRODUCT",
                        help="pin a product to a code, e.g. --map ITEM-A='Tea 95g'")
    args = parser.parse_args(argv)

    mapping = {}
    for pair in args.map:
        code, _, product = pair.partition("=")
        if code and product:
            mapping[product.strip()] = code.strip()

    try:
        log, mapping = convert(Path(args.input), args.shift_days, mapping)
    except (ValueError, FileNotFoundError) as exc:
        print(f"Cannot convert: {exc}")
        return 1

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    log.to_csv(out, index=False)

    print("\nProduct → code mapping (keep this private, do not publish it):")
    for product, code in mapping.items():
        print(f"  {code}  ←  {product}")
    print(f"\nWrote {len(log)} rows to {out}")
    print(text_summary(log))

    for note in warnings(log):
        print(f"\nWARNING  {note}")

    problems = validate(log)
    if problems:
        print(f"\n{len(problems)} thing(s) still to check:")
        for i, problem in enumerate(problems, 1):
            print(f"  {i}. {problem}")
        return 1
    print("\nChecks passed — this file can be modelled as-is.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
