"""Central configuration for the shelf stock forecasting project.

All paths are resolved from the repository root so the scripts work from any
working directory. The random seed makes the alternative simulated baseline
reproducible; the working log is a real store log and is never generated.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUT_DIR = ROOT / "outputs"
FIGURE_DIR = OUTPUT_DIR / "figures"
MODEL_DIR = OUTPUT_DIR / "models"
REPORT_DIR = OUTPUT_DIR / "reports"
DASHBOARD_DIR = ROOT / "dashboard"

# The working log the whole pipeline reads: a real store log, pseudonymised on
# import. The file spans a 14-day study window; the shop was shut on three of
# those days, so 11 days actually carry counts.
RAW_LOG = RAW_DIR / "shop_log_14days.csv"
# The alternative seeded simulation, written only when the generator is run
# explicitly. It is kept for reproducibility and is never the working log.
SIM_BASELINE = RAW_DIR / "simulated_baseline_14days.csv"
MODELLING_SET = PROCESSED_DIR / "modelling_dataset.csv"
FEATURES_FULL = PROCESSED_DIR / "features_full.csv"
PREDICTIONS = PROCESSED_DIR / "test_predictions.csv"
METRICS = MODEL_DIR / "metrics.json"

SEED = 20261124

# ---------------------------------------------------------------------------
# Provenance. The working log is counts written down in one neighbourhood
# general store between 26 Nov and 9 Dec 2026 and supplied for this project.
# The import step replaced the shop and product names with codes, dropped the
# shop column and kept no brand, price or supplier field. The mapping between
# product names and ITEM-A/B/C is deliberately NOT stored in this repository.
# ---------------------------------------------------------------------------
DATASET_NAME = ("Real store log, 26 Nov – 9 Dec 2026 "
                "(11 observed days of a 14-day window, pseudonymised)")
DATA_IS_SIMULATED = False
PROVENANCE_LABEL = ("seeded simulation baseline" if DATA_IS_SIMULATED
                    else "pseudonymised store log")

# Cover fields for the printed brief (GROUP / REG # / MEMBERS). Comma-separated
# lists, in the same order: the i-th registration number belongs to the i-th
# member. Re-run `dsf.make_reports` after changing them to update the PDF, the
# deck and the dashboard footer.
GROUP_REG = "FA23-BSE-088, FA23-BSE-105, FA23-BSE-081"
GROUP_MEMBERS = "Nemat Ullah, Saud Akbar Khan, Muhammad Waleed"

# Course and cover fields. The student names and registration numbers above come
# from the group; the instructor name is the one field the group must confirm
# with the course office before printing. It is deliberately a neutral label
# rather than a guessed person's name.
COURSE_CODE = "DSC293"
COURSE_NAME = "Data Science Fundamentals"
COURSE_TITLE = "DSC293 — Data Science Fundamentals"
PROJECT_ID = "14 / 35"
PROJECT_AREA = "Food & Shops"
INSTRUCTOR = "DSC293 course instructor"
SEMESTER = "Fall 2026"
SUBMISSION_DATE = "19 December 2026"

# Screenshots of the running dashboard, captured from the app itself and embedded
# in the report and deck. They live with the other figures so a rebuild never
# silently drops them.
DASHBOARD_HOME_SHOT = FIGURE_DIR / "dashboard_home.png"
DASHBOARD_PREDICT_SHOT = FIGURE_DIR / "dashboard_predict.png"


def group_line() -> str:
    """One-line group identity for the report, deck and dashboard footer.

    Pairs names with registration numbers when the two lists line up, and falls
    back to a plain line (or fill-in placeholders) when they do not, so a
    half-edited cover can never print a wrong pairing.
    """
    regs = [part.strip() for part in GROUP_REG.replace(";", ",").split(",")
            if part.strip()]
    names = [part.strip() for part in GROUP_MEMBERS.replace(";", ",").split(",")
             if part.strip()]
    if names and len(names) == len(regs):
        people = " · ".join(f"{name} ({reg})" for name, reg in zip(names, regs))
        return f"Group: {people}"
    reg = " / ".join(regs) or "__________"
    members = ", ".join(names) or "____________________"
    return f"Group REG #: {reg}   ·   Members: {members}"


ITEM_CATEGORIES = {
    "ITEM-A": "egg trays (30-count)",
    "ITEM-B": "crisp packets",
    "ITEM-C": "match boxes",
}

# Three calendar days inside the window have no rows at all. The log's own notes
# explain them ("back after 2 days off" on 2 Dec, "missed yesterday" on 7 Dec).
# They are declared here so the validator treats them as documented gaps instead
# of a silent defect, and no count is invented to fill them.
GAP_DAYS = ("2026-11-30", "2026-12-01", "2026-12-06")
GAP_REASONS = {
    "2026-11-30": "shop closed — two days off",
    "2026-12-01": "shop closed — two days off",
    "2026-12-06": "visit missed — noted on 7 Dec",
}

TEST_DAYS = 4
# On this shelf the evening check sells a median of 3 units, restocks start at a
# median of 7 units left, and a median refill is 10 units. Six units is roughly
# two evenings' trade — the point where the next check is worth bringing
# forward. It flags 16 of 129 checks (12%), so the alert stays meaningful.
LOW_STOCK_THRESHOLD = 6

# The alternative simulation keeps its own 14-day settings so it stays
# reproducible and is never confused with the working log's dates.
SIM_START_DATE = "2026-11-07"
SIM_DAYS = 14

SLOTS = ("pre_morning", "post_morning", "pre_evening", "post_evening")
SALE_PERIODS = {"pre_morning": 0.0, "post_morning": 0.85,
                "pre_evening": 0.0, "post_evening": 1.25}

# Only anonymous codes and aggregate counts are stored: no brand, price,
# supplier or shopkeeper identity is recorded (see safety note in README).
ITEM_PROFILES = {
    "ITEM-A": {"opening": 48, "base_sales": 5.0, "restock": 24,
               "reorder_point": 14, "capacity": 72, "weekend_lift": 1.35,
               "noise": 1.6},
    "ITEM-B": {"opening": 30, "base_sales": 3.0, "restock": 18,
               "reorder_point": 9, "capacity": 54, "weekend_lift": 1.15,
               "noise": 1.1},
    "ITEM-C": {"opening": 60, "base_sales": 7.0, "restock": 30,
               "reorder_point": 18, "capacity": 90, "weekend_lift": 1.50,
               "noise": 2.0},
}

NUMERIC_FEATURES = (
    "stock_count", "restocked", "day_index", "slot_index", "is_weekend",
    "prev_sales", "rolling_sales_3", "checks_since_restock", "days_since_prev",
    "next_slot_index", "next_is_sale", "next_weekend", "expected_sales_next",
    "expected_restock_next", "restock_risk_next",
)
CATEGORICAL_FEATURES = ("item_code", "slot", "next_slot")
FEATURE_COLUMNS = CATEGORICAL_FEATURES + NUMERIC_FEATURES
TARGET = "remaining_count"


def ensure_dirs() -> None:
    """Create every output directory used by the pipeline."""
    for folder in (RAW_DIR, PROCESSED_DIR, FIGURE_DIR, MODEL_DIR, REPORT_DIR,
                   DASHBOARD_DIR):
        folder.mkdir(parents=True, exist_ok=True)
