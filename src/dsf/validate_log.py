"""Check a hand-kept or Excel-exported log before it touches the models.

Usage::

    PYTHONPATH=src .venv/bin/python -m dsf.validate_log
    PYTHONPATH=src .venv/bin/python -m dsf.validate_log path/to/real_log.csv

Exit code 0 means the file is usable as-is; 1 means fix the listed problems.
Nothing is written or overwritten.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import RAW_LOG, ROOT
from .dataset import describe, load_raw, text_summary, validate, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", default=str(RAW_LOG),
                        help="CSV to check (default: data/raw/shop_log_14days.csv)")
    args = parser.parse_args(argv)
    path = Path(args.path)

    if not path.exists():
        print(f"No such file: {path}")
        return 1

    try:
        df = load_raw(path)
    except ValueError as exc:
        print(f"FAIL  {path}\n  {exc}")
        return 1

    if df.empty:
        print(f"File:    {path}\n\nThis file has a header but no rows — it looks "
              "like a blank template.\nFill it in first (one row per item per "
              "check), then run this check again.")
        return 1

    shown = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    print(f"File:    {shown}")
    print(f"Summary: {text_summary(df)}")

    info = describe(df)
    expected = info["n_items"] * info["n_days"] * info["n_slots"]
    print(f"Grid:    {info['n_items']} items × {info['n_days']} days × "
          f"{info['n_slots']} slots = {expected} expected rows, {info['n_rows']} present")
    if info["gap_days"]:
        print(f"Window:  {info['span_days']} calendar days, {info['n_days']} observed, "
              f"{len(info['gap_days'])} documented gap day(s) "
              f"({', '.join(info['gap_days'])}) — see config.GAP_DAYS")

    for note in warnings(df):
        print(f"\nWARNING  {note}")

    problems = validate(df)
    if not problems:
        print("\nOK — every check passed. This log can be modelled as-is.")
        return 0

    print(f"\n{len(problems)} problem(s) to fix:\n")
    for i, problem in enumerate(problems, 1):
        print(f"  {i}. {problem}")
    print("\nFixes: keep one row per item per check, write 0 (not blank) when nothing "
          "was added,\nand record every refill in 'restocked'. Rows you could not "
          "observe should be left out\nentirely rather than estimated.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
