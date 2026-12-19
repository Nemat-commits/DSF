"""Read, normalise and describe the shelf log — whatever shape it has.

A hand-typed store log and the optional simulated baseline share the same five
columns::

    date,item_code,slot,stock_count,restocked

Nothing in this module assumes three items, fourteen days or four slots, so a
different store log can replace the current one without editing the modelling
code. ``validate`` returns human-readable problems instead of raising, which is
what the ``dsf.validate_log`` command prints before you train on hand-typed data.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from .config import GAP_DAYS, GAP_REASONS, RAW_LOG, SLOTS

REQUIRED_COLUMNS = ("date", "item_code", "slot", "stock_count", "restocked")
OPTIONAL_COLUMNS = ("note", "notes", "time", "observer")


def normalise(df: pd.DataFrame, *, path: str | Path | None = None) -> pd.DataFrame:
    """Clean a raw table: tidy headers, parse dates, coerce counts, sort rows."""
    frame = df.copy()
    frame.columns = [str(c).strip().lower().replace(" ", "_") for c in frame.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in frame.columns]
    if missing:
        where = f" in {path}" if path else ""
        raise ValueError(
            f"Missing required column(s){where}: {', '.join(missing)}. "
            f"Expected exactly: {', '.join(REQUIRED_COLUMNS)} "
            "(extra columns such as 'note' are allowed)."
        )

    for col in ("item_code", "slot"):
        frame[col] = frame[col].astype(str).str.strip()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce").dt.normalize()
    for col in ("stock_count", "restocked"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce")

    frame = frame.dropna(subset=["date", "stock_count", "restocked"])
    frame["stock_count"] = frame["stock_count"].round().astype(int)
    frame["restocked"] = frame["restocked"].round().astype(int)
    keep = [c for c in frame.columns if c in REQUIRED_COLUMNS or c in OPTIONAL_COLUMNS]
    keep += [c for c in frame.columns if c not in keep]
    frame = frame[keep]
    # Sort by the real check order. Alphabetical order would put post_evening
    # first and make every hand-read row look like it travelled back in time.
    rank = {slot: i for i, slot in enumerate(SLOTS)}
    frame["_slot_rank"] = frame["slot"].map(rank).fillna(len(SLOTS)).astype(int)
    frame = frame.sort_values(["item_code", "date", "_slot_rank", "slot"])
    return frame.drop(columns="_slot_rank").reset_index(drop=True)


def load_raw(path: str | Path | None = None) -> pd.DataFrame:
    """Load the working log (defaults to ``data/raw/shop_log_14days.csv``)."""
    csv_path = Path(path) if path is not None else RAW_LOG
    frame = pd.read_csv(csv_path, comment="#")
    return normalise(frame, path=csv_path)


def slot_order(df: pd.DataFrame) -> list[str]:
    """Canonical slot order: the four known slots first, then anything else."""
    present = list(dict.fromkeys(df["slot"]))
    known = [s for s in SLOTS if s in present]
    extra = sorted(s for s in present if s not in SLOTS)
    return known + extra


def sale_slots(df: pd.DataFrame) -> list[str]:
    """Slots after which a sale period has happened (used for charts)."""
    from .config import SALE_PERIODS

    return [s for s in slot_order(df) if SALE_PERIODS.get(s, 0.0) > 0]


def describe(df: pd.DataFrame) -> dict:
    """Small summary used by the report, deck and console output."""
    dates = pd.to_datetime(df["date"])
    slots = slot_order(df)
    days = sorted(dates.dt.normalize().unique())
    items = sorted(df["item_code"].unique())
    gaps = missing_days(df)
    return {
        "n_rows": len(df),
        "n_items": len(items),
        "n_days": len(days),
        "n_slots": len(slots),
        "items": items,
        "slots": slots,
        "sale_slots": sale_slots(df),
        "start": dates.min().date().isoformat(),
        "end": dates.max().date().isoformat(),
        "span_days": (dates.max() - dates.min()).days + 1,
        "gap_days": [day.date().isoformat() for day in sorted(gaps)],
        "checks_per_item_per_day": round(len(df) / max(len(items) * len(days), 1), 2),
        "items_per_day": round(len(df) / max(len(days), 1), 2),
        "missing_checks": _missing_checks(df, items, slots),
        "expected_rows": len(items) * len(days) * len(slots),
    }


def _missing_checks(df: pd.DataFrame, items: list[str], slots: list[str]) -> list[str]:
    """Scheduled checks absent from a day that was otherwise observed.

    Whole days with no rows are gaps (reported separately); counting their
    checks here would triple-count the same absence and drown the real result.
    """
    have = set(zip(df["date"], df["item_code"], df["slot"]))
    out: list[str] = []
    for day in sorted(df["date"].unique()):
        for item in items:
            for slot in slots:
                if (day, item, slot) not in have:
                    out.append(f"{pd.Timestamp(day).date()} {item} {slot}")
    return out


def missing_days(df: pd.DataFrame) -> dict[pd.Timestamp, list[str]]:
    """Calendar days inside the study window on which no item was checked.

    The log is arranged as an item × day × slot grid. A day where the shop was
    shut and a day where the visit was missed look identical in the file, so the
    only honest treatment is to name both and let the reader decide.
    """
    frame = df.copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    items = sorted(frame["item_code"].unique())
    present = set(frame["date"])
    out: dict[pd.Timestamp, list[str]] = {}
    for day in pd.date_range(frame["date"].min(), frame["date"].max(), freq="D"):
        if day not in present:
            out[day] = items
    return out


def documented_gap_days() -> set[pd.Timestamp]:
    """The gap days declared in ``config.GAP_DAYS`` (normalised timestamps)."""
    return {pd.Timestamp(day).normalize() for day in GAP_DAYS}


def validate(df: pd.DataFrame,
             documented_gaps: set | None = None) -> list[str]:
    """Return a list of problems with a log. Empty list means it is usable.

    Checks the things that actually break a hand-kept log: duplicate checks,
    impossible counts, refills that were not recorded, and missing days that
    would silently shorten the study. Days declared in ``config.GAP_DAYS`` are
    treated as documented, not as defects; pass ``documented_gaps=set()`` to
    see them again.
    """
    problems: list[str] = []
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    if df.empty:
        return ["The log has no usable rows (dates or counts could not be read)."]
    gaps = (documented_gap_days() if documented_gaps is None
            else {pd.Timestamp(d).normalize() for d in documented_gaps})

    unknown_slots = sorted(set(df["slot"]) - set(SLOTS))
    if unknown_slots:
        problems.append(
            "Unknown slot name(s): " + ", ".join(unknown_slots)
            + f". Use exactly: {', '.join(SLOTS)} (or fewer of them)."
        )

    dupes = df[df.duplicated(["date", "item_code", "slot"], keep=False)]
    if not dupes.empty:
        pairs = sorted({(str(r.date.date()), r.item_code, r.slot)
                        for r in dupes.itertuples(index=False)})
        shown = "; ".join(f"{d} {i} {s}" for d, i, s in pairs[:5])
        problems.append(f"{len(pairs)} duplicated check(s), e.g. {shown}")

    negatives = df[(df["stock_count"] < 0) | (df["restocked"] < 0)]
    if not negatives.empty:
        problems.append(f"{len(negatives)} row(s) with a negative count or refill.")

    # Sort by the real check order, not alphabetically ("post_evening" would
    # otherwise sort before "pre_morning" and every refill would look wrong).
    rank = {slot: i for i, slot in enumerate(slot_order(df))}
    ordered = df.assign(_slot_rank=df["slot"].map(rank))

    for item, group in ordered.groupby("item_code"):
        group = group.sort_values(["date", "_slot_rank"])
        full = pd.date_range(group["date"].min(), group["date"].max(), freq="D")
        missing = sorted(set(full) - set(group["date"]) - gaps)
        if missing:
            shown = ", ".join(d.date().isoformat() for d in missing[:5])
            problems.append(
                f"{item}: {len(missing)} day(s) with no check at all ({shown}"
                f"{', …' if len(missing) > 5 else ''}). Fill them or note the gap."
            )

        prev_stock = group["stock_count"].shift(1)
        implied = (prev_stock + group["restocked"] - group["stock_count"])
        bad = group[implied < 0]
        if not bad.empty:
            first = bad.iloc[0]
            problems.append(
                f"{item}: {len(bad)} row(s) where the count rose without a recorded "
                f"refill (first at {first['date'].date()} {first['slot']}). "
                "Did you forget to write restocked?"
            )
    return problems


def warnings(df: pd.DataFrame) -> list[str]:
    """Things that are not errors but must be said out loud about the data.

    A shelf that genuinely runs out is not a broken log — but a third of the
    target values sitting at zero changes what the model can show, so it belongs
    in the report rather than in a rejection.
    """
    frame = df.copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    out: list[str] = []
    for item, group in frame.groupby("item_code"):
        zero = int((group["stock_count"] == 0).sum())
        if zero > len(group) * 0.25:
            out.append(
                f"{item}: stock is 0 in {zero} of {len(group)} checks "
                f"({zero / len(group):.0%}). The target is trivially zero that "
                "often, so MAE flatters the model and R² drops; state this in the "
                "report rather than treating it as an error."
            )
    gaps = missing_days(frame)
    if gaps:
        listed = ", ".join(day.date().isoformat() for day in sorted(gaps))
        reasons = [f"{day.date().isoformat()} — {GAP_REASONS[day.date().isoformat()]}"
                   for day in sorted(gaps)
                   if day.date().isoformat() in GAP_REASONS]
        out.append(
            f"{len(gaps)} calendar day(s) of the study window carry no checks: "
            f"{listed}. "
            + ("Declared gaps: " + "; ".join(reasons) + ". " if reasons else "")
            + "They are left empty rather than filled with invented counts, and "
              "the gap shows up as a longer interval between checks."
        )
    missing_checks = describe(frame)["missing_checks"]
    if missing_checks:
        shown = "; ".join(missing_checks[:3])
        out.append(
            f"{len(missing_checks)} scheduled check(s) inside an observed day are "
            f"absent (e.g. {shown}). That day's next-check interval is longer for "
            "the affected item, and no count was invented to close the gap."
        )
    spread = frame.groupby("item_code")["stock_count"].median()
    if len(spread) > 1 and spread.max() > 0 and spread.min() / spread.max() < 0.4:
        out.append(
            "Median shelf levels differ by more than 2.5× between items: "
            + ", ".join(f"{k}={int(v)}" for k, v in spread.items())
            + ". That is good for the model, but the same low-stock threshold may "
              "not suit every item — consider a per-item alert level."
        )
    return out


def text_summary(df: pd.DataFrame) -> str:
    """One-block description for the terminal."""
    info = describe(df)
    return (
        f"{info['n_rows']} rows · {info['n_items']} items "
        f"({', '.join(info['items'])}) · {info['n_days']} days "
        f"({info['start']} → {info['end']}) · {info['n_slots']} slots "
        f"({', '.join(info['slots'])})"
    )


def items_in(df: pd.DataFrame) -> Iterable[str]:
    return sorted(df["item_code"].unique())
