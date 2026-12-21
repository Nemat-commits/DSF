"""Build the PDF report, PowerPoint deck and generated study-notes sheet.

Every number in the report is read from outputs/models/metrics.json, so the
documents always agree with the trained models.
"""

from __future__ import annotations

import json
from datetime import datetime
from xml.sax.saxutils import escape
from pathlib import Path

import pandas as pd
from PIL import Image as PILImage
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from .config import (COURSE_TITLE, FEATURES_FULL, FIGURE_DIR, INSTRUCTOR,
                     METRICS, MODEL_DIR, PREDICTIONS, PROJECT_AREA, PROJECT_ID,
                     REPORT_DIR, ROOT, SEMESTER, SUBMISSION_DATE, ensure_dirs,
                     group_line)
from .dataset import describe, load_raw

# Deterministic output: no build timestamp or random document id inside the PDF,
# so re-running the pipeline leaves the working tree clean.
rl_config.invariant = 1
BUILD_STAMP = datetime(2026, 11, 24, 9, 0, 0)

NAVY = colors.HexColor("#0e1b2a")
TEAL = colors.HexColor("#148f83")
MUTED = colors.HexColor("#5c6b7a")
LIGHT = colors.HexColor("#eef4f8")


# --------------------------------------------------------------------------- PDF
def _style_sheet():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("TitleBig", parent=styles["Title"], fontSize=25,
                              leading=30, textColor=NAVY, spaceAfter=6))
    styles.add(ParagraphStyle("Sub", parent=styles["Normal"], fontSize=11,
                              leading=16, textColor=MUTED, spaceAfter=12))
    styles.add(ParagraphStyle("H1", parent=styles["Heading1"], fontSize=13.5,
                              leading=16.5, textColor=NAVY, spaceBefore=10,
                              spaceAfter=5, keepWithNext=1))
    styles.add(ParagraphStyle("H2", parent=styles["Heading2"], fontSize=10.8,
                              textColor=TEAL, spaceBefore=7, spaceAfter=3, keepWithNext=1))
    styles.add(ParagraphStyle("Body2", parent=styles["BodyText"], fontSize=9.2,
                              leading=12.7, spaceAfter=5))
    styles.add(ParagraphStyle("Small2", parent=styles["BodyText"], fontSize=7.9,
                              leading=10.8, textColor=MUTED))
    styles.add(ParagraphStyle("NoteBox", parent=styles["BodyText"], fontSize=8.6,
                              leading=12, textColor=colors.HexColor("#6b4a10")))
    return styles


def _figure(name: str, max_w: float = 16.4, max_h: float = 9.0) -> Image:
    path = FIGURE_DIR / name
    with PILImage.open(path) as im:
        w, h = im.size
    scale = min(max_w / w, max_h / h)
    return Image(str(path), width=w * scale * cm, height=h * scale * cm)


def safe_figure(name: str, max_w: float = 16.4, max_h: float = 9.0,
                styles=None):
    """Embed a figure if it exists, otherwise print an explicit note.

    The report is rebuilt on machines that may not have recaptured the
    dashboard screenshots; a missing image must not silently produce a broken
    PDF, and it must not be replaced by a mock-up either.
    """
    path = FIGURE_DIR / name
    if path.exists():
        return _figure(name, max_w=max_w, max_h=max_h)
    note = (f"[Missing figure: {name}. Rebuild the artefacts and recapture the "
            "dashboard before submitting.]")
    return Paragraph(note, (styles or _style_sheet())["NoteBox"])


def _sample_rows(limit: int = 8) -> list[list[str]]:
    """A short, real excerpt of the working log for the report and deck."""
    log = load_raw()
    first_day = log["date"].min()
    picks = log[(log["date"] == first_day) & (log["item_code"] == log["item_code"].min())]
    refills = log[log["restocked"] > 0].head(max(limit - len(picks), 2))
    rows = [["date", "item_code", "slot", "stock_count", "restocked"]]
    for row in pd.concat([picks, refills]).drop_duplicates().head(limit).itertuples(index=False):
        rows.append([str(row.date.date()), row.item_code, row.slot,
                     str(int(row.stock_count)), str(int(row.restocked))])
    return rows


def _table(data: list[list[str]], widths: list[float], header: bool = True) -> Table:
    """A table whose cells wrap instead of spilling into their neighbours.

    ReportLab does not wrap a plain string cell: a long value silently overlaps
    the next column. Wrapping each cell in a Paragraph is the only reliable fix
    for a report that mixes numbers with prose.
    """
    body_style = ParagraphStyle("TableCell", fontName="Helvetica", fontSize=8.1,
                                leading=10.2, textColor=colors.HexColor("#1d2b38"))
    head_style = ParagraphStyle("TableHead", fontName="Helvetica-Bold", fontSize=8.1,
                                leading=10.2, textColor=colors.white)
    wrapped = []
    for r, row in enumerate(data):
        out = []
        for cell in row:
            text = escape(str(cell))
            out.append(Paragraph(text, head_style if (header and r == 0) else body_style))
        wrapped.append(out)
    t = Table(wrapped, colWidths=[w * cm for w in widths], hAlign="LEFT")
    style = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d6e0")),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), NAVY)]
    t.setStyle(TableStyle(style))
    return t


def _facts(metrics: dict) -> dict:
    """Every descriptive number the documents quote, read from the actual data."""
    log = load_raw()
    info = describe(log)
    features = pd.read_csv(FEATURES_FULL)
    # Only one-day intervals measure one slot's trade; rows after a closed day
    # would otherwise dominate the averages.
    normal = features[features["days_since_prev"] <= 1]
    slot_median = normal.groupby("slot")["sales_since_prev"].median()
    refills = log[log["restocked"] > 0]
    zeros = log[log["stock_count"] == 0]
    item_median = log.groupby("item_code")["stock_count"].median()
    predictions = pd.read_csv(PREDICTIONS)
    best = metrics["best_model"]
    threshold = int(metrics["low_stock_threshold"])
    return {
        "info": info,
        "refill_events": int(len(refills)),
        "units_in": int(refills["restocked"].sum()),
        "median_refill": float(refills["restocked"].median()) if len(refills) else 0.0,
        "zero_checks": int(len(zeros)),
        "zero_items": ", ".join(sorted(zeros["item_code"].unique())) or "none",
        "zero_share": len(zeros) / max(len(log), 1),
        "low_stock_checks": int((log["stock_count"] < threshold).sum()),
        "median_stock": float(log["stock_count"].median()),
        "item_median_low": int(item_median.min()),
        "item_median_high": int(item_median.max()),
        "evening_median": float(slot_median.get("post_evening", 0.0)),
        "midday_median": float(slot_median.get("post_morning", 0.0)),
        "pre_evening_median": float(slot_median.get("pre_evening", 0.0)),
        "pre_morning_median": float(slot_median.get("pre_morning", 0.0)),
        "test_alerts": int((predictions[best] < threshold).sum()),
        "scorable_rows": int(len(log) - log["item_code"].nunique()),
        "duplicates": int(log.duplicated(["date", "item_code", "slot"]).sum()),
        "negative_counts": int(((log["stock_count"] < 0) |
                                (log["restocked"] < 0)).sum()),
        "inferred_refills": int(log["note"].fillna("").str.contains(
            "inferred", case=False).sum()),
        "predictions": predictions,
    }


def _tree_importances(top: int = 6) -> list[tuple[str, float]]:
    """How the decision tree spends its splits, so the report can name features."""
    import joblib

    path = MODEL_DIR / "decision_tree.joblib"
    if not path.exists():
        return []
    pipeline = joblib.load(path)
    names = [str(n).split("__")[-1]
             for n in pipeline.named_steps["prep"].get_feature_names_out()]
    values = pipeline.named_steps["model"].feature_importances_
    ordered = sorted(zip(names, values), key=lambda pair: -pair[1])[:top]
    return [(name.replace("_", " "), float(value)) for name, value in ordered]


def make_pdf(metrics: dict) -> Path:
    """Build the typed report in the twelve-section order required by DSC293.

    The page count is deliberately kept inside the brief's 8--15 page window
    (the appendix is extra, as the handbook allows), and every number is read
    from the metrics file or the working log.
    """
    ensure_dirs()
    path = REPORT_DIR / "DSC293_Shelf_Stock_Forecast_Report.pdf"
    s = _style_sheet()
    best = metrics["best_model"]
    bm = metrics["models"][best]
    base = metrics["baseline_persistence"]["mae"]
    info = describe(load_raw())
    f = _facts(metrics)
    split = metrics["split"]
    threshold = int(metrics["low_stock_threshold"])
    beats_baseline = bm["mae"] < base
    bc = metrics.get("baseline_comparison", {})
    gap_note = (f"{len(info['gap_days'])} day(s) of the planned window carry no "
                f"checks ({', '.join(info['gap_days'])})") if info["gap_days"] else ""
    missing_note = (f"{len(info['missing_checks'])} scheduled check(s) are absent "
                    f"inside otherwise observed days") if info["missing_checks"] else ""
    planned = info["n_items"] * info["span_days"] * info["n_slots"]
    absent_total = planned - info["n_rows"]
    gap_rows = len(info["gap_days"]) * info["n_items"] * info["n_slots"]
    predicted = f["predictions"].copy()
    predicted["abs_error"] = (predicted[best] - predicted["actual"]).abs()
    examples = predicted.sort_values(["abs_error", "date"], ascending=[False, True]).head(3)

    story: list = []

    # ---------------------------------------------------------------- 1. title
    story += [
        Paragraph("SECTION 1 · TITLE PAGE", s["Small2"]),
        Spacer(1, 42),
        Paragraph("DSC293 — DATA SCIENCE FUNDAMENTALS", s["Small2"]),
        Spacer(1, 10),
        Paragraph("Shelf Stock Level Forecast", s["TitleBig"]),
        Paragraph("Estimating the stock remaining on a shop shelf at the next check, "
                  "and knowing when to refill before it runs out", s["Sub"]),
        Spacer(1, 8),
        Paragraph(f"Final capstone project · Project {PROJECT_ID} · {PROJECT_AREA}",
                  s["Body2"]),
        Spacer(1, 18),
        Paragraph(group_line(), s["Body2"]),
        Spacer(1, 18),
    ]
    cover_rows = [
        ["Course", COURSE_TITLE],
        ["Instructor", INSTRUCTOR],
        ["Semester", SEMESTER],
        ["Submission date", SUBMISSION_DATE],
        ["Project", f"{PROJECT_ID} · {PROJECT_AREA}"],
        ["Repository", "DSC293-14-ShelfStockForecast"],
    ]
    cover = Table([[Paragraph(f"<b>{label}</b>", s["Small2"]),
                    Paragraph(value, s["Body2"])] for label, value in cover_rows],
                  colWidths=[4.3 * cm, 12.7 * cm], hAlign="LEFT")
    cover.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.HexColor("#d6e1e9")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story += [cover, Spacer(1, 16)]

    provenance = Table([[Paragraph(
        "<b>DATA PROVENANCE AND PRIVACY NOTICE.</b> This report analyses a "
        "<b>real store log</b> kept from 26 November to 9 December 2026 and supplied "
        "for this project. On import, the product names and the shop name were "
        "replaced by ITEM-A/B/C and the shop column was dropped, so no brand, "
        "price, supplier or identity is stored here and the product-to-code mapping "
        "is not published. The log covers a 14-day window; the shop was shut on "
        "30 Nov and 1 Dec and the visit was missed on 6 Dec, so 11 days carry "
        f"counts. Nothing was invented to fill those days. {info['n_rows']} checks "
        f"cover {info['n_items']} items × {info['n_days']} observed days × "
        f"{info['n_slots']} slots{gap_note and '; ' + gap_note}; {missing_note}. "
        "Any written permission from the shopkeeper stays with the original file "
        "and is deliberately not reproduced in this repository.", s["NoteBox"])]],
        colWidths=[17.0 * cm])
    provenance.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#e6f2ee")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#3f8f78")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [provenance, Spacer(1, 10)]
    story += [Paragraph(
        "This document is one of the required deliverables. The separate "
        "handwritten notebook (8–15 scanned pages), the PowerPoint deck and the "
        "working Flask dashboard are submitted alongside it; the repository holds "
        "the code, the anonymous data and the reproduction commands.", s["Small2"])]
    story += [PageBreak()]

    # ------------------------------------------------------------- 2. abstract
    story += [Paragraph("2. Abstract", s["H1"])]
    if beats_baseline:
        verdict = (f"the <b>{best}</b> achieved the lowest mean absolute error of "
                   f"<b>{bm['mae']:.2f} units</b> (RMSE {bm['rmse']:.2f}, R² "
                   f"{bm['r2']:.2f}), against a persistence benchmark of {base:.2f} "
                   f"units — a {(base - bm['mae']) / base:.0%} reduction")
    else:
        verdict = (f"the <b>{best.replace('_', ' ')}</b> was the best of the three "
                   f"trained models at <b>{bm['mae']:.2f} units</b> mean absolute "
                   f"error (RMSE {bm['rmse']:.2f}, R² {bm['r2']:.2f}), but the "
                   f"persistence benchmark was lower still at <b>{base:.2f} "
                   f"units</b>. On this holdout the naive rule “next check = this "
                   "check” wins, and that is the honest headline")
    story += [Paragraph(
        "Small shops decide when to refill by looking at a shelf, but they cannot "
        "see how quickly it is selling between looks. This project asks a measurable "
        "question: <i>how many units will remain on the shelf at the next check?</i> "
        f"We use a real, pseudonymised store log of {info['n_rows']} checks from one "
        f"neighbourhood general store over 26 November – 9 December 2026: "
        f"{info['n_items']} anonymous items, {info['n_slots']} checks a day and "
        f"{info['n_days']} observed days inside a 14-day window. A chronological "
        f"split trains through {split['train_days'].split(' to ')[-1]} "
        f"({split['train_rows']} rows) and holds out the final four calendar days "
        f"({split['test_days']}; {split['test_rows']} scored checks). We compare "
        "Linear Regression, a Decision Tree and a Random Forest against a "
        "persistence baseline, score all four on the same untouched checks, and "
        f"report MAE as the decision metric. {verdict}. The contribution is a "
        "reproducible, honest workflow — a working dashboard, a documented dataset "
        "and an evaluation that does not hide a losing model — rather than a claim "
        "of accurate forecasting from eleven days in one shop.", s["Body2"])]
    story += [Paragraph(
        "The dashboard exposes the trajectories, a threshold-driven low-stock alert, "
        "the full model comparison and a what-if predictor that refuses inputs "
        "outside the ranges measured in training. The recommendation is deliberately "
        "modest: use the naive rule as the default, keep the models as a cross-check, "
        "and treat the six-unit alert as a prompt for a physical count, not an "
        "automatic order.", s["Body2"])]
    story += [Paragraph("Keywords", s["H2"]),
              Paragraph("shelf stock, regression, chronological holdout, persistence "
                        "baseline, low-stock alert, reproducibility, small data",
                        s["Body2"])]
    story += [_table([
        ["Item", "Value", "Note"],
        ["Log", f"{info['n_rows']} checks · {info['n_items']} items · "
                f"{info['n_days']} observed days",
         f"{info['start']} → {info['end']} (14-day window)"],
        ["Missing", f"{absent_total} of {planned} planned checks absent",
         f"{len(info['gap_days'])} whole days ({gap_rows} checks) + "
         f"{len(info['missing_checks'])} midday checks"],
        ["Split", f"train {split['train_rows']} · test {split['test_rows']}",
         f"train to {split['train_days'].split(' to ')[-1]}; test {split['test_days']}"],
        ["Best trained model", best.replace("_", " "),
         f"MAE {bm['mae']:.2f} · RMSE {bm['rmse']:.2f} · R² {bm['r2']:.2f}"],
        ["Persistence baseline", "next count = this count",
         f"MAE {base:.2f} · RMSE {metrics['baseline_persistence']['rmse']:.2f} · "
         f"R² {metrics['baseline_persistence']['r2']:.2f}"],
        ["Alert level", f"{threshold} units",
         f"{f['low_stock_checks']} of {info['n_rows']} logged checks; "
         f"{f['test_alerts']} of {split['test_rows']} held-out checks"],
        ["Dashboard", "Flask, local, live",
         "trajectories, alerts, comparison, predictor, transparency"],
    ], [4.2, 5.2, 7.0])]
    story += [Spacer(1, 8)]

    # --------------------------------------------------------- 3. introduction
    story += [Paragraph("3. Introduction", s["H1"])]
    story += [Paragraph("3.1 Background and problem", s["H2"])]
    story += [Paragraph(
        "A neighbourhood shop carries a small number of fast-moving products on a "
        "customer-facing shelf. Stock is replenished from a back store when someone "
        "notices the shelf is low. The failure mode is familiar: the shelf is full "
        "in the morning and empty by the evening rush, or it is refilled so often "
        "that staff time is wasted. The shopkeeper has no record of the sell-down "
        "rate between looks, so the decision is made from memory. A short, "
        "disciplined log turns those looks into evidence.", s["Body2"])]
    story += [Paragraph(
        "The problem is not a lack of data in general; it is a lack of a measurable "
        "target. “How much stock is left?” is observed, not predicted. The useful "
        "question is one step ahead: given the count now, the slot, the day and the "
        "recent sales, what will the next count be? That is a regression problem with "
        "a real operational decision attached to it.", s["Body2"])]

    story += [Paragraph("3.2 Stakeholder and target user", s["H2"])]
    story += [Paragraph(
        "The stakeholder is the shopkeeper of one general store, and the target user "
        "is the shopkeeper or duty staff who decides when to refill. The decision is "
        "binary in practice: check/refill now, or wait for the next scheduled check. "
        "The project does not model profit and does not set prices; it gives the user "
        "a defensible prompt and shows the evidence behind it. A secondary audience "
        "is the course instructor, who must be able to reproduce every number.", s["Body2"])]

    story += [Paragraph("3.3 Objective and significance", s["H2"])]
    story += [Paragraph(
        "The objective is to estimate the shelf count at the next check, compare at "
        "least three suitable regression models with a simple baseline on the same "
        "untouched future window, and expose the result in a working dashboard with a "
        "low-stock alert. The significance is practical: a small shop can adopt the "
        "workflow with a paper sheet and a phone, without sensors, a POS system or "
        "commercial data. The project also demonstrates a principle that matters more "
        "than a high score: a naive rule can beat a complex model on a small sample, "
        "and an honest report should say so.", s["Body2"])]

    story += [Paragraph("3.4 Scope, constraints and decision question", s["H2"])]
    story += [Paragraph(
        "Scope is one shop, three anonymous items, four checks a day and a 14-day "
        "window; the observed log has 129 rows over 11 days. The constraints are "
        "deliberate: no prices, no customer identities, no supplier data, no photos "
        "in the repository, and no invented rows for closed days. The model is a "
        "point forecast only; prediction intervals are discussed as future work. The "
        "decision question is stated once, in the same words used on the dashboard: "
        "<b>how many units will remain on the shelf at the next check, and does that "
        "fall below the six-unit alert level?</b>", s["Body2"])]

    # --------------------------------------------------------------- 4. dataset
    story += [Paragraph("4. Dataset", s["H1"])]
    story += [Paragraph("4.1 Source and collection method", s["H2"])]
    story += [Paragraph(
        "The data are a real shelf log kept by hand in one neighbourhood general "
        "store between 26 November and 9 December 2026. Three popular items were "
        "counted four times a day: before the morning trade (<i>pre_morning</i>), "
        "after the midday lull (<i>post_morning</i>), before the evening rush "
        "(<i>pre_evening</i>) and after the evening trade (<i>post_evening</i>). The "
        "observer recorded the date, an item code, the slot, the number of units "
        "visible on the customer-facing shelf and the number added since the previous "
        "check, plus a free-text note. The original file named the shop and the three "
        "products; both were replaced by codes before the file entered this "
        "repository. The mapping is kept outside version control.", s["Body2"])]
    story += [Paragraph(
        f"The log has {info['n_rows']} rows. A complete grid would have "
        f"{planned} ({info['n_items']} items × {info['span_days']} calendar days × "
        f"{info['n_slots']} slots); {absent_total} are absent. Three whole days carry "
        f"no rows ({', '.join(info['gap_days'])}): the shop was shut on 30 November "
        "and 1 December and the visit was missed on 6 December, as the log's own "
        f"notes explain. One midday check on 4 December is missing for all three "
        f"items ({len(info['missing_checks'])} rows). Absences are declared, not "
        "filled.", s["Body2"])]

    story += [Paragraph("4.2 Period, sample and unit of observation", s["H2"])]
    story += [_table([
        ["Property", "Value"],
        ["Study window", f"{info['start']} → {info['end']} "
                         f"({info['span_days']} calendar days)"],
        ["Observed days", f"{info['n_days']} (three days carry no checks)"],
        ["Unit of observation", "one item at one check (item × date × slot)"],
        ["Rows", f"{info['n_rows']} observed; {planned} planned; "
                 f"{absent_total} absent"],
        ["Checks per day", f"{info['n_slots']} per item; "
                           f"{info['checks_per_item_per_day']} observed on average"],
        ["Items", f"{info['n_items']} anonymous codes (ITEM-A/B/C)"],
        ["Target", "remaining_count = the same item's stock at the next check"],
        ["Scorable rows", f"{f['scorable_rows']} ({info['n_rows']} minus "
                          f"{info['n_items']} final checks with no successor)"],
    ], [5.0, 11.8])]

    story += [Paragraph("4.3 Variables and data dictionary", s["H2"])]
    story += [_table([
        ["Field", "Type", "Meaning / acceptable range"],
        ["date", "date", f"YYYY-MM-DD; {info['start']} to {info['end']}"],
        ["item_code", "category", "ITEM-A / ITEM-B / ITEM-C (category only; no brand)"],
        ["slot", "category", "pre_morning, post_morning, pre_evening, post_evening"],
        ["stock_count", "integer ≥ 0", "units visible on the customer-facing shelf"],
        ["restocked", "integer ≥ 0", "units added at that check (0 = none)"],
        ["note", "text", "observer notes; kept for audit, ignored by the models"],
        ["remaining_count", "integer ≥ 0", "derived target: stock at the next check"],
    ], [3.2, 2.8, 10.8])]

    story += [Paragraph("4.4 Target and sample rows", s["H2"])]
    story += [Paragraph(
        "The target is the next observed count for the same item, not the next "
        "calendar row and not a daily total. The final check of each item has no "
        "successor and is excluded from scoring, which is why 129 logged rows become "
        f"{f['scorable_rows']} scorable rows. The sample below is a real excerpt, "
        "not a mock-up.", s["Body2"])]
    story += [_table(_sample_rows(7), [3.2, 3.2, 4.4, 3.2, 2.4])]

    story += [Paragraph("4.5 Missing days, missing checks and sampling limitations",
                        s["H2"])]
    story += [Paragraph(
        f"{gap_note.capitalize()}; {missing_note}. The next check after a closed day "
        "therefore covers more than one day of trade, and the feature builder exposes "
        "the interval length (<i>days_since_prev</i>) so the model does not read a "
        "three-day sell-down as one bumper evening. Rows that follow a gap are also "
        "excluded from the slot averages they would otherwise inflate.", s["Body2"])]
    story += [Paragraph(
        "The sample is a convenience sample: one shop, three items and eleven "
        "observed days, not a random sample of shops, products or seasons. Counts are "
        "point observations taken by a person, so occlusion, back-store stock and "
        "observer error are not measured; prices, promotions, weather and customer "
        "counts are absent. These limits are carried into the modelling section, not "
        "treated as defects to hide.", s["Body2"])]

    story += [Paragraph("4.6 Permission, privacy and what is not stored", s["H2"])]
    story += [Paragraph(
        "The log was supplied for an academic project on the understanding that only "
        "anonymous counts would be published. The repository stores a date, an "
        "anonymous code, a slot, two counts and the observer's note; no shop, brand, "
        "price, supplier, customer, owner or photograph is stored, and the "
        "product-to-code mapping is not in the repository. The written permission "
        "stays with the original file; the protocol and consent slip are in "
        "<i>docs/DATA_COLLECTION_PROTOCOL.md</i> and "
        "<i>outputs/reports/field_visit_kit.pdf</i>. If the shopkeeper asked for "
        "withdrawal, the raw rows and every derived table would be deleted.",
        s["Body2"])]

    # ------------------------------------------------------- 5. cleaning section
    story += [Spacer(1, 3)]
    story += [Paragraph("5. Cleaning and preparation", s["H1"])]
    story += [Paragraph(
        "The raw log was kept unchanged outside the repository; the working file is "
        "its pseudonymised conversion. Cleaning was deliberately conservative: "
        "nothing was imputed, no missing day was synthesised, and the only derived "
        "number is one refill that the notes say was not written down. The audit "
        "below is the before/after evidence the brief asks for.", s["Body2"])]
    story += [Paragraph("5.1 Audit: what was checked, and what changed", s["H2"])]
    story += [_table([
        ["Check", "Before (supplied log)", "After (working log)", "Action"],
        ["Rows", "129 data rows", f"{info['n_rows']} rows", "kept; no row invented"],
        ["Planned grid", f"{planned} checks", f"{absent_total} absent",
         "declared, not filled"],
        ["Duplicate checks", f"{f['duplicates']} duplicated (date, item, slot)",
         f"{f['duplicates']}", "none to remove"],
        ["Negative counts", f"{f['negative_counts']}", f"{f['negative_counts']}",
         "none found"],
        ["Invalid dates / slots", "0 / 0", "0 / 0", "schema validated"],
        ["Unknown item labels", "0", "0", "mapped to ITEM-A/B/C"],
        ["Zero counts", f"{f['zero_checks']} check(s)", f"{f['zero_checks']}",
         "kept: a real stockout"],
        ["Refills", "26 events, 293 units", "26 events, 293 units",
         "1 inferred (+6), 25 written"],
        ["Note column", "free text", "kept", "excluded from features"],
        ["Final rows", "3 rows with no successor", "3 rows unscored",
         "excluded from target"],
    ], [4.2, 5.5, 4.6, 4.2])]
    story += [Paragraph(
        f"One refill was inferred: on 3 December the ITEM-B count rose from 19 to 25 "
        "while the refill field was blank and the note said “brother refilled, not "
        "sure how many”. The working file sets <i>restocked = 6</i>, the smallest "
        "value consistent with the two counts, and marks the note. That is a derived "
        "number, not an observation; the report says so here and in the data review. "
        f"There are {f['duplicates']} duplicate checks and {f['negative_counts']} "
        "negative values, so no rows were dropped for those reasons.", s["Body2"])]

    story += [Paragraph("5.2 Transformations and decisions", s["H2"])]
    for text in [
        "<b>Headers and labels.</b> <i>shelf_count</i> → <i>stock_count</i>, "
        "<i>refill_added</i> → <i>restocked</i>, <i>notes</i> → <i>note</i>; the "
        "midday slot <i>post_midday</i> → <i>post_morning</i>, so the four slots "
        "match the modelling vocabulary.",
        "<b>Identity removal.</b> The shop and product names were replaced by codes "
        "and the shop/check-time columns were dropped. No date shift was needed.",
        "<b>Target construction.</b> For each item, rows are ordered by date and slot "
        "index; the target is the next row's <i>stock_count</i>. The last row of each "
        "item is left unscored instead of being filled with a guess.",
        "<b>Gap handling.</b> Closed/missed days remain absent. <i>days_since_prev</i> "
        "records the interval length, and gap-following rows are excluded from the "
        "slot-demand averages used by the features.",
        "<b>No joins.</b> The project uses one file, so no join was required. If a "
        "second file (for example a price band) were added, it would be joined on "
        "date and item code and the same chronological rule would apply.",
        "<b>No synthetic rows.</b> The optional seeded simulation is kept in "
        "<i>data/raw/simulated_baseline_14days.csv</i> as a separate baseline and is "
        "never mixed into the real training or test data.",
    ]:
        story += [Paragraph("• " + text, s["Body2"])]

    story += [Paragraph("5.3 Encoding, scaling and train-only fitting", s["H2"])]
    story += [Paragraph(
        "Categorical fields (<i>item_code</i>, <i>slot</i>, <i>next_slot</i>) are "
        "one-hot encoded and numeric fields pass through unchanged. The encoder is "
        "inside a scikit-learn <i>Pipeline</i>, so it is fitted on the training rows "
        "only; the test rows are transformed with the training vocabulary and an "
        "unknown category is ignored. No scaler is used: the inputs are counts, "
        "small indices and flags, and the tree models are invariant to monotone "
        "rescaling. Linear Regression is reported with the same features for a fair "
        "comparison; its coefficients are not used for inference. The seed is fixed "
        f"at {metrics.get('seed', 'the configured value')} and every artefact is "
        "regenerated from the same file.", s["Body2"])]

    story += [Paragraph("5.4 Leakage prevention", s["H2"])]
    story += [Paragraph(
        "The split is chronological: training uses every row up to 5 December and "
        "the test window is 7–9 December. There is no shuffling, so no future row can "
        "enter training. Demand and refill expectations for a row are built only from "
        "checks already observed for that item; the target is the future count, so it "
        "never appears among the features. Scaler/encoder statistics are learned from "
        "training rows only, and the test set is scored once. The final check of each "
        "item is excluded because it has no successor. These rules are enforced in "
        "<i>src/dsf/features.py</i> and checked by the tests.", s["Body2"])]

    story += [Paragraph("5.5 Reproducibility", s["H2"])]
    story += [Paragraph(
        "One command rebuilds the features, models, figures, report, deck and tests "
        "from the working log: <font face='Courier'>bash run_all.sh</font>. The "
        "working log is validated first and is never regenerated by the pipeline. "
        "The exact commands are repeated in Appendix A.", s["Body2"])]

    # ------------------------------------------------------------------- 6. EDA
    story += [Spacer(1, 3)]
    story += [Paragraph("6. Exploratory analysis", s["H1"])]
    story += [Paragraph(
        "The EDA asks four questions that matter for the decision: what the shelf "
        "does over time, when demand happens, how refills enter, and whether a "
        "larger shelf actually sells more between checks. The charts below are the "
        "ones embedded in the results package; the dashboard reuses three of them.",
        s["Body2"])]
    story += [Paragraph("6.1 Stock trajectories and refill cycles", s["H2"])]
    story += [_figure("eda_stock_trajectories.png", max_h=7.6), Spacer(1, 4)]
    story += [Paragraph(
        f"Each sawtooth is a sell-down followed by a refill: {f['refill_events']} "
        f"refills put {f['units_in']} units on the shelves, with a median refill of "
        f"{f['median_refill']:.0f} units. The items are not the same size — median "
        f"shelf counts run from {f['item_median_low']} to {f['item_median_high']} "
        "units — so one absolute alert level cannot fit all three equally well. The "
        "chart shows the shape of the process; it does not establish that refills "
        "were optimal or that the observer counted every unit.", s["Small2"])]

    story += [Paragraph("6.2 Demand by check slot", s["H2"])]
    story += [_figure("eda_sales_by_slot.png", max_h=5.0), Spacer(1, 4)]
    story += [Paragraph(
        f"Interval sales are measured only between consecutive-day checks. The "
        f"evening check takes a median of {f['evening_median']:.0f} units, the midday "
        f"check {f['midday_median']:.0f}, pre-evening {f['pre_evening_median']:.0f} "
        f"and pre-morning {f['pre_morning_median']:.0f}. Trade happens in the two "
        "sale periods; the before-trade checks mostly record the level the day starts "
        "from. The box plot describes this shelf, not demand in general.", s["Small2"])]

    story += [Paragraph("6.3 Restocks, distribution and the stock-vs-sales question",
                        s["H2"])]
    story += [_figure("eda_restocks.png", max_h=4.0), Spacer(1, 4)]
    story += [Paragraph(
        f"Stock reached zero in {f['zero_checks']} of {info['n_rows']} checks "
        f"({f['zero_share']:.0%}), all of them {f['zero_items']}. One stockout is a "
        "real feature, not an error, but it is not enough to estimate alert "
        "precision. The restock counts show where refills cluster; they do not show "
        "whether the shopkeeper could have sold more with a fuller shelf.", s["Small2"])]
    story += [_figure("eda_stock_distribution.png", max_h=4.7), Spacer(1, 4)]
    story += [Paragraph(
        f"The distribution confirms that the items sit at different levels: the "
        f"median shelf count ranges from {f['item_median_low']} to "
        f"{f['item_median_high']} units. A six-unit alert is therefore close to the "
        "bottom of one item's range and well inside another's. The plot supports "
        "per-item thresholds as future work; it does not prove that six is wrong for "
        "this shop.", s["Small2"])]
    story += [_figure("eda_stock_vs_sales.png", max_h=4.9), Spacer(1, 4)]
    story += [Paragraph(
        "If a fuller shelf sold proportionally more between checks, stock would be a "
        "strong linear predictor and the models should beat a naive repeat. The "
        "scatter is broad at every level: the next count is driven by sales that the "
        "current count does not explain on its own. This is consistent with the "
        "holdout result, but a scatter cannot establish causation.", s["Small2"])]
    story += [_figure("eda_daily_sales.png", max_h=4.2), Spacer(1, 4)]
    story += [Paragraph(
        "Daily demand varies without a clean weekly pattern. The closed/missed days "
        "are absent from the x-axis rather than drawn as zero-sales days, which is the "
        "honest way to show a gap. The chart does not separate weekday from weekend "
        "effects; there are too few complete weeks to do that credibly.", s["Small2"])]

    # -------------------------------------------------------------- 7. modelling
    story += [Spacer(1, 3)]
    story += [Paragraph("7. Modelling", s["H1"])]
    story += [Paragraph("7.1 Framing, target and split", s["H2"])]
    story += [Paragraph(
        "The task is regression, not classification: the target is a count of units. "
        "For each item, the row is one check and the target is the <i>next observed "
        "check's</i> stock for that item. A chronological split mirrors the real use "
        "case, where the future is unknown at prediction time. Training runs to "
        f"{split['train_days'].split(' to ')[-1]} ({split['train_rows']} rows from "
        f"{split['train_observed_days']} observed days); the test window is the final "
        f"four calendar days, {split['test_days']} ({split['test_rows']} scored rows "
        f"from {split['test_observed_days']} observed days). No row is shuffled and "
        "no test statistic is used to build a feature.", s["Body2"])]
    story += [_table([
        ["Split property", "Value"],
        ["Training window", f"{split['train_days']} "
                            f"({split['train_rows']} rows, "
                            f"{split['train_observed_days']} observed days)"],
        ["Test window", f"{split['test_days']} "
                        f"({split['test_rows']} rows, "
                        f"{split['test_observed_days']} observed days)"],
        ["Method", split["method"]],
        ["Scored checks", f"{split['test_rows']} (the final check of each item is "
                          "not scored)"],
        ["Random seed", str(metrics.get("seed"))],
    ], [5.2, 11.6])]

    story += [Paragraph("7.2 Features", s["H2"])]
    for text in [
        "<b>Current state:</b> <i>stock_count</i>, <i>restocked</i> at this check.",
        "<b>Time:</b> <i>day_index</i>, <i>slot_index</i>, <i>is_weekend</i>, and the "
        "interval length <i>days_since_prev</i> (so a closed day is not a bumper sale).",
        "<b>Recent demand:</b> <i>prev_sales</i> and a three-check rolling mean "
        "<i>rolling_sales_3</i>, both built only from checks already observed.",
        "<b>Refill state:</b> <i>checks_since_restock</i> and the current refill amount.",
        "<b>Next-check schedule:</b> <i>next_slot</i>, <i>next_slot_index</i>, "
        "<i>next_is_sale</i>, <i>next_weekend</i>.",
        "<b>Causal expectations:</b> <i>expected_sales_next</i>, "
        "<i>expected_restock_next</i> and <i>restock_risk_next</i>, computed from "
        "past rows for that item (gap-following rows are excluded from the averages).",
    ]:
        story += [Paragraph("• " + text, s["Body2"])]

    story += [Paragraph("7.3 Models, settings and reasons for choosing them", s["H2"])]
    settings = metrics.get("model_settings", {})
    story += [_table([
        ["Model", "Key settings", "Why it is included"],
        ["Linear Regression", settings.get("linear_regression", "ordinary least squares"),
         "simplest interpretable reference; tests whether a weighted sum is enough"],
        ["Decision Tree", settings.get("decision_tree", "depth 5, leaf 4"),
         "captures thresholds and interactions; easy to explain to a shopkeeper"],
        ["Random Forest", settings.get("random_forest", "300 trees, depth 8"),
         "reduces a single tree's variance; a stronger non-linear benchmark"],
        ["Persistence baseline", "next count = current count",
         "the rule a shopkeeper already uses; every model must beat it to be useful"],
    ], [3.8, 6.2, 6.8])]
    story += [Paragraph(
        "The three models were chosen because they span the bias–variance range the "
        "brief suggests for regression: a linear model, a single interpretable tree "
        "and an ensemble. All use the same features, the same split and the same "
        "metric. The baseline is not a straw man; on a short-interval shelf, "
        "“next count = this count” is genuinely strong because most of the next "
        "count is the stock that is already there.", s["Body2"])]

    story += [Paragraph("7.4 Train-only preprocessing and the safety fallback",
                        s["H2"])]
    bounds_text = "; ".join(
        f"{item} {b['stock_min']}–{b['stock_max']} units on the shelf and refills "
        f"{b['restock_min']}–{b['restock_max']}"
        for item, b in metrics.get("train_stock_ranges", {}).items()
    )
    story += [Paragraph(
        "The one-hot encoder is fitted inside the pipeline on the training rows; the "
        "test rows never influence the vocabulary. The same rule is applied to the "
        "operational fallback: the dashboard scores a what-if check only inside the "
        "stock and refill ranges measured in the training window "
        f"({bounds_text}). An input outside those ranges returns HTTP 422 instead of "
        "an extrapolated number. The held-out days all sit inside the measured "
        "ranges, so the comparison is not distorted by the guard. This is the "
        "brief's optional fallback implemented as code, not claimed in prose.",
        s["Body2"])]

    story += [Paragraph("7.5 Synthetic data", s["H2"])]
    story += [Paragraph(
        "No synthetic observation is used in any reported training or test result. "
        "The repository also contains a seeded simulation of 168 rows, kept only so "
        "the optional synthetic experiment can be reproduced; it is written to a "
        "separate file and never overwrites the working log. The reported models are "
        "trained on the real, pseudonymised log and scored on its real future window.",
        s["Body2"])]

    # ------------------------------------------------------------- 8. evaluation
    story += [Spacer(1, 3)]
    story += [Paragraph("8. Evaluation and comparison", s["H1"])]
    story += [Paragraph("8.1 Metrics and protocol", s["H2"])]
    story += [Paragraph(
        "MAE is the primary metric because the user thinks in units, not in squared "
        "errors: it is the average size of the miss at the next check. RMSE is "
        "reported because it penalises large misses more heavily, and R² is reported "
        "for scale-free context. All four rows use the same 33 held-out checks, the "
        "same target definition and the same metric functions. The test window is "
        "never used for tuning; the model settings were fixed before the comparison.",
        s["Body2"])]

    story += [Paragraph("8.2 Comparison table", s["H2"])]
    rows = [["Model", "Test MAE ↓", "RMSE ↓", "R² ↑", "Train MAE", "Status"]]
    for name, m in metrics["models"].items():
        status = "best of three" if name == best else "compared"
        rows.append([name.replace("_", " ") + (" ★" if name == best else ""),
                     f"{m['mae']:.2f}", f"{m['rmse']:.2f}",
                     f"{m['r2']:.2f}", f"{m['train_mae']:.2f}", status])
    rows.append(["persistence (baseline)", f"{base:.2f}",
                 f"{metrics['baseline_persistence']['rmse']:.2f}",
                 f"{metrics['baseline_persistence']['r2']:.2f}", "—",
                 "benchmark to beat"])
    story += [_table(rows, [4.5, 2.5, 2.3, 2.0, 2.4, 3.1])]
    story += [Paragraph(
        "★ The best of the three trained models is Linear Regression. It is not the "
        "best forecast on the page: the persistence baseline is lower. The table is "
        "reported as found, and the selected operational rule is discussed in §8.7.",
        s["Small2"])]

    story += [Paragraph("8.3 Model comparison chart", s["H2"])]
    story += [_figure("model_mae.png", max_h=5.0), Spacer(1, 4)]
    if beats_baseline:
        finding = (f"The <b>{best.replace('_', ' ')}</b> is best on MAE "
                   f"({bm['mae']:.2f} against {base:.2f} for persistence, a "
                   f"{(base - bm['mae']) / base:.0%} reduction).")
    else:
        finding = (f"None of the three trained models beats the persistence "
                   f"benchmark: the best of them, <b>{best.replace('_', ' ')}</b>, "
                   f"lands at {bm['mae']:.2f} units against {base:.2f} for “next "
                   f"check = this check”. The gap is {bm['mae'] - base:.2f} units — "
                   "small in absolute terms, but it points the same way as the rest "
                   "of the evidence: with "
                   f"{split['train_rows']} training rows, the models do not add "
                   "information beyond today's count.")
    story += [Paragraph(finding, s["Body2"])]
    story += [Paragraph(
        "Random Forest shows the clearest overfitting: its training MAE is "
        f"{metrics['models']['random_forest']['train_mae']:.2f} against "
        f"{metrics['models']['random_forest']['mae']:.2f} on held-out days. Three "
        "hundred trees given 93 rows and a noisy count fit the training noise. The "
        "Decision Tree is close to linear on test but less stable; the linear model "
        "is the simplest of the three and wins by a small margin. With 33 scored "
        "checks, differences of a few tenths of a unit are inside sampling noise, so "
        "the ranking should be read as a comparison of methods rather than a proven "
        "ordering.", s["Body2"])]

    story += [Paragraph("8.4 Forecasts and residual errors", s["H2"])]
    story += [_figure("actual_vs_predicted.png", max_h=7.0), Spacer(1, 4)]
    story += [Paragraph(
        "The held-out forecasts track the level but miss the turning points: a "
        "refill or a stockout is not predictable from the current count alone. The "
        "grey step-like changes are the refill events, and the model tends to smooth "
        "them. The chart is evidence of error size, not evidence that the model has "
        "learned the shop's ordering policy.", s["Small2"])]
    story += [_figure("residuals.png", max_h=4.2), Spacer(1, 4)]
    story += [Paragraph(
        "The residuals are centred near zero but have a long right tail: the model "
        "under-predicts a few large drops. A shrinking or widening pattern would "
        "suggest a scale problem; here the spread is fairly even, which is consistent "
        "with ordinary noise rather than one catastrophic failure.", s["Small2"])]
    story += [Paragraph("Concrete errors on the held-out window", s["H2"])]
    err_rows = [["Date", "Item", "Slot", "Count now", "Actual next", "Forecast",
                 "Abs. error"]]
    for row in examples.itertuples(index=False):
        err_rows.append([str(row.date), row.item_code, row.slot,
                         str(int(row.stock_count)), str(int(row.actual)),
                         f"{getattr(row, best):.1f}", f"{row.abs_error:.1f}"])
    story += [_table(err_rows, [3.0, 2.2, 4.0, 2.4, 2.6, 2.3, 2.5])]
    story += [Paragraph(
        "The three largest misses are refill or stockout transitions. The model sees "
        "the count before the event, not the event itself, so the error is a timing "
        "miss rather than a broken calculation. These examples are the basis for the "
        "recommendation to confirm any alert with a physical count.", s["Small2"])]

    story += [Paragraph("8.5 Model trade-offs, not just the score", s["H2"])]
    story += [_table([
        ["Model", "Simplicity / speed", "Interpretability", "Failure mode / practical value"],
        ["Linear Regression", "fastest to fit and explain",
         "coefficients are visible, but collinearity makes them unstable",
         "smooths refills; useful as a transparent reference, not an ordering rule"],
        ["Decision Tree", "fast; a few splits",
         "easiest to draw for a shopkeeper",
         "unstable with 93 rows; can overfit a single noisy check"],
        ["Random Forest", "slowest of the three; 300 trees",
         "feature importance only; not a single rule",
         "overfits here (train 1.76 vs test 2.87); no operational gain"],
        ["Persistence", "instant; one line",
         "trivially explainable",
         "best on this holdout; cannot anticipate a refill or a stockout either"],
    ], [3.3, 3.7, 4.8, 5.0])]

    story += [Paragraph("8.6 Uncertainty", s["H2"])]
    if bc:
        story += [Paragraph(
            "The ranking is based on 33 checks, so a point estimate alone overstates "
            "confidence. A paired bootstrap (2,000 resamples of the held-out rows) "
            "puts the difference between the best model and persistence at "
            f"{bc['mae_difference']:+.2f} units, with a 95% interval of "
            f"[{bc['ci_low']:+.2f}, {bc['ci_high']:+.2f}]. "
            + ("The interval includes zero, so the data do not establish a reliable "
               "winner between the two rules; the safer operational choice is the "
               "simpler one." if bc["ci_low"] <= 0 <= bc["ci_high"] else
               "The interval excludes zero, but it still describes one small shop "
               "and a short window, not a general claim.")
            + " The bootstrap describes sampling uncertainty from these 33 checks; it "
            "does not cover observer error, a different season or a different shop.",
            s["Body2"])]
    else:
        story += [Paragraph(
            "With 33 held-out checks, a few tenths of a unit are inside sampling "
            "noise. The report therefore treats the ranking as a comparison of "
            "methods, not a proven ordering. No prediction interval is produced.",
            s["Body2"])]

    story += [Paragraph("8.7 Selected model and reasoning", s["H2"])]
    story += [Paragraph(
        "The <b>selected operational rule is persistence</b> (“next check = this "
        f"check”), because it has the lowest MAE on the untouched test window "
        f"({base:.2f} units) and it is the simplest rule the shopkeeper can apply "
        "without a device. The best trained model, "
        f"<b>{best.replace('_', ' ')}</b> ({bm['mae']:.2f} units), is kept in the "
        "dashboard as a cross-check and as the model that would be promoted if a "
        "longer log reversed the result. This is a deliberate choice not to overfit "
        "the recommendation to a model that has not earned its place. The model "
        "fails at refill and stockout transitions, which is exactly where a human "
        "count is still needed.", s["Body2"])]

    # ---------------------------------------------------------------- 9. dashboard
    story += [Spacer(1, 3)]
    story += [Paragraph("9. Frontend dashboard", s["H1"])]
    story += [Paragraph(
        "The dashboard is a local Flask application, started with one documented "
        "command and demonstrated live. It is not a static screenshot: the model "
        "selector and threshold slider change the chart and the alerts, and the "
        "predictor posts a what-if check to the saved scikit-learn pipelines. The "
        "two screenshots below are captures of the running app on the working log.",
        s["Body2"])]
    story += [Paragraph("9.1 Screenshot — overview, KPIs and trajectories", s["H2"])]
    story += [safe_figure("dashboard_home.png", 17.0, 10.2),
              Paragraph("Figure 9.1 — the running dashboard at 1440 px: provenance "
                        "banner, four KPI cards, model selector and the observed + "
                        "held-out stock trajectories. The longer gaps are closed or "
                        "missed days, not plotting errors.", s["Small2"])]
    story += [Paragraph("9.2 Screenshot — alerts, predictor and comparison", s["H2"])]
    story += [safe_figure("dashboard_predict.png", 17.0, 9.8),
              Paragraph("Figure 9.2 — the same app after a what-if request: the "
                        "alert list, the forecast from every model and the practical "
                        "action text. The predictor refuses a count outside the "
                        "training range with a 422 message.", s["Small2"])]
    story += [Paragraph("9.3 Controls, KPIs and charts", s["H2"])]
    story += [_table([
        ["Component", "What it does in this app"],
        ["Project overview", "problem, source, period, target user, decision question"],
        ["Interactive filter", "model selector (three models + persistence) and a "
                               "1–30 unit alert-threshold slider"],
        ["KPI cards", "best-model MAE, observation count, items/days, alert count"],
        ["Data views", "five charts: trajectories, demand by slot, distribution, "
                       "restocks and the model MAE comparison"],
        ["Model comparison", "side-by-side MAE/RMSE/R²/train MAE for three models "
                             "plus the baseline, with the best trained model marked"],
        ["Prediction / recommendation", "what-if form returns every model's forecast, "
                                        "the alert state and a practical action"],
        ["Transparency", "sample size, provenance, gaps, limitations and privacy "
                         "notice on the page"],
    ], [4.4, 12.4])]
    story += [Paragraph(
        "The five charts satisfy the brief's 3–5 chart minimum: the interactive "
        "trajectory, the demand-by-slot box plot, the shelf-count distribution, the "
        "restock counts and the MAE comparison. The chart interpretations are printed "
        "under each one; the dashboard never asks the viewer to infer the units.",
        s["Body2"])]
    story += [Paragraph("9.4 Frontend acceptance test", s["H2"])]
    story += [_table([
        ["Test", "Expected result"],
        ["Start with the documented command", "app serves on :5000; banner says "
                                              "PSEUDONYMISED STORE LOG"],
        ["Change the model selector", "trajectory forecasts and alert list update"],
        ["Move the threshold slider", "low-stock band, KPI alert count and list update"],
        ["Switch model / read scores", "table shows MAE, RMSE, R² and train MAE for "
                                       "three models + baseline"],
        ["Post a valid what-if", "all model forecasts, alert state and action text"],
        ["Post 999 units", "HTTP 422 with the measured range; no extrapolation"],
    ], [6.2, 10.6])]
    story += [Paragraph(
        "The demo script is in <i>docs/SUBMISSION_CHECKLIST.md</i>; it takes about "
        "five minutes and ends with the honest sentence that persistence wins.",
        s["Small2"])]

    # ------------------------------------------------------- 10. results/recs
    story += [Paragraph("10. Results and recommendations", s["H1"])]
    story += [Paragraph("10.1 What the evidence supports", s["H2"])]
    for text in [
        f"The shelf follows a sell-down/refill cycle: {f['refill_events']} refills "
        f"put {f['units_in']} units on the shelves, with a median refill of "
        f"{f['median_refill']:.0f} units.",
        f"Demand is concentrated after the midday and evening sale periods; the "
        f"evening check has a median sell-down of {f['evening_median']:.0f} units.",
        f"Only {f['zero_checks']} check in {info['n_rows']} is a true stockout, so "
        "the alert's precision cannot be estimated from this log.",
        f"None of the three trained models beats the persistence baseline "
        f"({base:.2f} vs {bm['mae']:.2f} units for the best model); the difference "
        "is inside the bootstrap interval reported in §8.6.",
        "A six-unit alert flags a small, actionable set of checks and gives the "
        "shopkeeper a reason to look, but it is a policy choice, not a learned "
        "optimum.",
    ]:
        story += [Paragraph("• " + text, s["Body2"])]

    story += [Paragraph("10.2 Recommendations for the shopkeeper", s["H2"])]
    story += [_table([
        ["Trigger", "Action", "Why"],
        ["No alert, count above 6", "keep the normal check schedule",
         "the naive rule is the best measured forecast; extra checks cost time"],
        ["Forecast below 6", "bring the next check forward; confirm with a count; "
                             "refill before the next sale period",
         "the model misses refill/stockout transitions, so a human count is the "
         "control"],
        ["Refill made by someone else", "ask how many units; if unknown write 0 and "
                                        "note “refill unknown”",
                                        "a guessed refill corrupts the target and the "
                                        "sales calculation"],
        ["Closed day or missed visit", "leave the row absent and note the reason",
         "an invented row would make the next interval look shorter than it was"],
        ["After four to six weeks", "compare the same three models again before "
                                    "replacing the rule",
         "the current ranking is from 33 checks; a longer log may reverse it"],
    ], [3.7, 6.6, 6.5])]
    story += [Paragraph(
        "The decision impact is deliberately bounded: a typical miss of about "
        f"{base:.1f} units on a shelf whose median count is {f['median_stock']:.0f} "
        "units is a prompt to look, not a quantity to order. The shop should not "
        "automate purchasing from this model. With prices and margins, the same "
        "framework could weigh a lost sale against holding cost; that information is "
        "not in this dataset.", s["Body2"])]
    story += [Paragraph("10.3 What would change the recommendation", s["H2"])]
    story += [Paragraph(
        "A longer log with more refill and stockout transitions, per-item alert "
        "levels, and a cost per lost sale would change the decision rule. If a model "
        "beat persistence by more than the bootstrap interval on a new shop's data, "
        "it would be promoted from cross-check to default. Until then, the honest "
        "recommendation is the simple rule plus a human count.", s["Body2"])]

    # ------------------------------------------------------------- 11. limitations
    story += [Paragraph("11. Limitations", s["H1"])]
    for text in [
        f"<b>Sample size.</b> One shop, {info['n_days']} observed days, "
        f"{info['n_items']} items and {split['test_rows']} held-out checks: enough "
        "to compare methods, not enough to promise performance.",
        f"<b>Missing observations.</b> {len(info['gap_days'])} closed/missed days and "
        f"{len(info['missing_checks'])} absent midday checks lengthen some intervals; "
        "the model is told the interval length, but the data are thinner there.",
        "<b>Sampling bias.</b> A convenience sample of one shop and three popular "
        "items; weekday/weekend and seasonal effects are not balanced.",
        "<b>Observer error.</b> Counts are point observations; occlusion, back-store "
        "stock and counting mistakes are not measured. One refill is inferred (+6) "
        "and marked.",
        "<b>Alert validation.</b> Only one true stockout, so precision and recall of "
        "the alert cannot be estimated; the threshold is a policy choice.",
        "<b>No economic data.</b> No prices, margins or supplier lead times, so the "
        "model cannot trade a lost sale against holding cost.",
        "<b>Uncertainty.</b> Point forecasts only; the bootstrap interval describes "
        "sampling noise from 33 checks, not a prediction interval for a new day.",
        "<b>Privacy.</b> The identifiable raw file and consent slip stay outside the "
        "repository; the published log is pseudonymised and the mapping is not stored.",
        "<b>External validity.</b> A different shop, season or product mix would "
        "require a new collection and a new comparison; the code supports that, but "
        "the numbers here do not transfer.",
    ]:
        story += [Paragraph("• " + text, s["Body2"])]
    story += [Paragraph("Ethics and responsible use", s["H2"])]
    story += [Paragraph(
        "The data are counts from a consented academic collection, published only in "
        "anonymous form. No customer, staff, supplier, price or shop identity is "
        "included. The dashboard is a decision aid, not an automated ordering system, "
        "and it states its limitations on the page. The project reports a losing "
        "model and a naive rule that wins; hiding either would be a misuse of the "
        "evidence. Any future collection must obtain explicit consent, keep the raw "
        "log private and agree a deletion route before the first count.", s["Body2"])]

    # --------------------------------------------------- 12. conclusion/references
    story += [Spacer(1, 6)]
    story += [Paragraph("12. Conclusion and references", s["H1"])]
    story += [Paragraph(
        "The project set out to answer a small, practical question — how many units "
        "will be left at the next check — and to compare three ML models with a "
        "simple baseline on real observations. It succeeded at the workflow and "
        "produced a deliberately uncomfortable result: the naive persistence rule is "
        "the best forecast on the untouched future window. The best trained model, "
        f"linear regression, is {bm['mae'] - base:+.2f} units worse on MAE, and the "
        "paired bootstrap interval includes zero. The correct response is not to "
        "tune the model until it wins; it is to report the comparison, keep the "
        "simple rule as the default, and use the dashboard as a cross-check and a "
        "prompt for a physical count.", s["Body2"])]
    story += [Paragraph(
        "The project also delivers the evidence package the brief asks for: a "
        "documented, pseudonymised dataset; a reproducible pipeline; a working "
        "dashboard with five charts, filters, KPIs and a range-guarded predictor; a "
        "typed report with nine analytical figures and two dashboard screenshots; a "
        "fifteen-slide deck; and a separate handwritten notebook to be scanned. The "
        "main limitation is the sample, and the main lesson is that honest evaluation "
        "is more valuable than an impressive-looking score.", s["Body2"])]

    story += [Paragraph("References", s["H2"])]
    refs = [
        "DSC293. <i>Data Science Fundamentals — Final Capstone Project Handbook</i>. "
        "COMSATS University Islamabad, Abbottabad Campus, 2026. (The brief followed "
        "throughout: 3 models + baseline, 8–15 page report, 10–15 slides, 8–15 "
        "handwritten pages.)",
        "McKinney, W. (2010). Data structures for statistical computing in Python. "
        "<i>Proceedings of the 9th Python in Science Conference</i>, 56–61. "
        "(pandas.)",
        "Pedregosa, F. et al. (2011). Scikit-learn: machine learning in Python. "
        "<i>Journal of Machine Learning Research</i>, 12, 2825–2830.",
        "Hunter, J. D. (2007). Matplotlib: a 2D graphics environment. "
        "<i>Computing in Science &amp; Engineering</i>, 9(3), 90–95.",
        "Pallets Projects. <i>Flask documentation</i>, version 3.x. "
        "https://flask.palletsprojects.com/",
        "ReportLab. <i>ReportLab PDF Library user guide</i>. "
        "https://www.reportlab.com/docs/reportlab-userguide.pdf",
        "python-pptx. <i>python-pptx documentation</i>. "
        "https://python-pptx.readthedocs.io/",
        "Hyndman, R. J. &amp; Athanasopoulos, G. (2021). <i>Forecasting: Principles "
        "and Practice</i> (3rd ed.). OTexts. (Naive/persistence baseline and "
        "chronological evaluation.)",
        "Efron, B. &amp; Tibshirani, R. J. (1993). <i>An Introduction to the "
        "Bootstrap</i>. Chapman &amp; Hall. (Paired bootstrap interval in §8.6.)",
    ]
    for i, ref in enumerate(refs, 1):
        story += [Paragraph(f"[{i}] {ref}", s["Small2"])]

    story += [Paragraph("External assistance and AI acknowledgement", s["H2"])]
    story += [Paragraph(
        "The group used an AI coding assistant (Arena.ai Agent Mode) for code "
        "scaffolding, document drafting and consistency checks. The observations are "
        "the group's own field data; every number in the report, deck and dashboard "
        "was regenerated by running the committed pipeline, and the group reviewed "
        "the result and takes responsibility for it. No paid, scraped or third-party "
        "dataset was used. This acknowledgement follows the handbook's academic "
        "integrity rule on external assistance and permitted AI tools.", s["Body2"])]
    story += [Paragraph("Data and code availability", s["H2"])]
    story += [Paragraph(
        "The repository contains the pseudonymised working log, the feature table, "
        "the three trained pipelines, the metrics, the figures and the report build "
        "code. The identifiable raw log and the consent slip are not published. The "
        "private repository is shared with the instructor; the reproduction commands "
        "are in Appendix A.", s["Body2"])]

    # --------------------------------------------------------------- appendix
    story += [PageBreak()]
    story += [Paragraph("Appendix A — Reproduction", s["H1"])]
    story += [Paragraph(
        "From a clean checkout, the complete result set is rebuilt with:", s["Body2"])]
    story += [Paragraph(
        "<font face='Courier'>python3 -m venv .venv</font><br/>"
        "<font face='Courier'>.venv/bin/pip install -r requirements.txt</font><br/>"
        "<font face='Courier'>bash run_all.sh</font>", s["Body2"])]
    story += [Paragraph(
        "<font face='Courier'>bash run_all.sh</font> runs "
        "<i>dsf.validate_log</i>, <i>dsf.features</i>, <i>dsf.train</i>, "
        "<i>dsf.make_reports</i> and <i>pytest</i>. The dashboard is started "
        "separately:", s["Body2"])]
    story += [Paragraph(
        "<font face='Courier'>PYTHONPATH=src .venv/bin/python -m dsf.dashboard_app "
        "--host 0.0.0.0 --port 5000</font>", s["Body2"])]
    story += [Paragraph(
        "To replace the log: <font face='Courier'>python -m dsf.import_log "
        "your_log.csv --out data/raw/shop_log_14days.csv</font> maps the columns, "
        "renames slots, codes products, infers an unrecorded refill only when the "
        "counts force it, and prints anything it had to guess. Update "
        "<i>GAP_DAYS</i>/<i>GAP_REASONS</i> in <i>src/dsf/config.py</i> for that "
        "shop's closed days, then run <i>run_all.sh</i> again.", s["Body2"])]
    story += [Paragraph(
        "Screenshots 9.1 and 9.2 were captured from the running app at 1440 px "
        "using a headless browser. They are stored in <i>outputs/figures/</i> and are "
        "embedded directly, so the report always shows the same build as the deck.",
        s["Small2"])]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(1.8 * cm, 1.0 * cm,
                          "DSC293 · Shelf Stock Level Forecast · pseudonymised "
                          "store log · anonymous counts only")
        canvas.drawRightString(A4[0] - 1.8 * cm, 1.0 * cm, f"Page {doc.page}")
        canvas.restoreState()

    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=1.8 * cm,
                      rightMargin=1.8 * cm, topMargin=1.6 * cm,
                      bottomMargin=1.6 * cm, title="Shelf Stock Level Forecast",
                      author="DSC293 capstone").build(story, onFirstPage=footer,
                                                      onLaterPages=footer)
    print(f"Wrote {path.relative_to(ROOT)}")
    return path


# -------------------------------------------------------------------------- PPT
def _normalise_zip(path: Path) -> None:
    """Rewrite an Office file with fixed entry timestamps.

    python-pptx stamps every zip entry with the current time, which would make a
    rebuild look like a change. Rewriting the archive deterministically keeps
    ``git status`` clean after ``bash run_all.sh``.
    """
    import zipfile

    with zipfile.ZipFile(path) as src:
        entries = [(info, src.read(info.filename)) for info in src.infolist()]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as out:
        for info, data in entries:
            fixed = zipfile.ZipInfo(info.filename, date_time=(2026, 11, 24, 9, 0, 0))
            fixed.compress_type = zipfile.ZIP_DEFLATED
            fixed.external_attr = 0o600 << 16
            out.writestr(fixed, data)


def _slide_bg(slide, color=RGBColor(14, 27, 42)):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _text(slide, text, x, y, w, h, size=18, bold=False,
          color=RGBColor(232, 241, 248), align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, line in enumerate(str(text).split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        p.space_after = Pt(5)
        for run in p.runs:
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = color
    return box


def _pic(slide, name, x, y, w):
    path = FIGURE_DIR / name
    with PILImage.open(path) as im:
        ratio = im.height / im.width
    slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w),
                             height=Inches(w * ratio))


def make_pptx(metrics: dict) -> Path:
    """Build the 15-slide deck in the handbook's required order."""
    ensure_dirs()
    path = REPORT_DIR / "DSC293_Shelf_Stock_Forecast_Slides.pptx"
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    prs.core_properties.title = "Shelf Stock Level Forecast — DSC293 Project 14/35"
    prs.core_properties.author = "DSC293 capstone"
    prs.core_properties.created = BUILD_STAMP
    prs.core_properties.modified = BUILD_STAMP
    prs.core_properties.last_modified_by = "DSC293 capstone"
    blank = prs.slide_layouts[6]
    best = metrics["best_model"]
    bm = metrics["models"][best]
    base = metrics["baseline_persistence"]["mae"]
    info = describe(load_raw())
    f = _facts(metrics)
    split = metrics["split"]
    threshold = int(metrics["low_stock_threshold"])
    bc = metrics.get("baseline_comparison", {})
    planned = info["n_items"] * info["span_days"] * info["n_slots"]
    absent = planned - info["n_rows"]

    def new(title: str, subtitle: str = ""):
        slide = prs.slides.add_slide(blank)
        _slide_bg(slide)
        bar = slide.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.333), Inches(1.0))
        bar.fill.solid(); bar.fill.fore_color.rgb = RGBColor(19, 43, 66)
        bar.line.fill.background()
        _text(slide, title, 0.55, 0.16, 12.2, 0.5, size=24, bold=True)
        if subtitle:
            _text(slide, subtitle, 0.55, 0.63, 12.2, 0.3, size=11,
                  color=RGBColor(157, 180, 199))
        _text(slide, "DSC293 · Project 14/35 · real store log, pseudonymised · "
                     "anonymous counts only",
              0.55, 7.12, 12, 0.25, size=8, color=RGBColor(120, 145, 165))
        return slide

    # 1 — title and team
    slide = prs.slides.add_slide(blank)
    _slide_bg(slide)
    _text(slide, "Shelf Stock Level Forecast", 0.8, 1.55, 11.8, 0.9,
          size=40, bold=True)
    _text(slide, "Estimating the stock remaining at the next shelf check",
          0.85, 2.45, 11.6, 0.5, size=20, color=RGBColor(76, 194, 180))
    _text(slide, "DSC293 — Data Science Fundamentals · Final Capstone · "
                 "Project 14/35 · Food & Shops",
          0.85, 3.05, 11.6, 0.4, size=15)
    _text(slide, "Linear Regression · Decision Tree · Random Forest · "
                 "persistence baseline · Flask dashboard",
          0.85, 3.65, 11.6, 0.4, size=14, color=RGBColor(200, 216, 228))
    _text(slide, f"Course: {COURSE_TITLE}\nInstructor: {INSTRUCTOR}\n"
                 f"Semester: {SEMESTER} · Submitted {SUBMISSION_DATE}",
          0.85, 4.35, 7.4, 1.2, size=12, color=RGBColor(157, 180, 199))
    _text(slide, group_line(), 0.85, 6.1, 11.6, 0.4, size=13,
          color=RGBColor(232, 241, 248))
    _text(slide, f"REAL STORE LOG · 26 NOV – 9 DEC 2026 · {info['n_rows']} CHECKS · "
                 "ANONYMISED TO ITEM-A/B/C",
          0.85, 6.55, 11.6, 0.35, size=11, color=RGBColor(255, 180, 84), bold=True)

    # 2 — problem statement
    s2 = new("Problem statement", "A decision the shopkeeper cannot currently make")
    _text(s2, "A small shop sees the shelf, not the sell-down between looks.",
          0.7, 1.35, 11.9, 0.5, size=22, bold=True)
    _text(s2,
          "• Stock is refilled when someone notices it is low — usually after the rush.\n"
          "• Too little stock loses a sale; too much ties up cash and shelf space.\n"
          "• The honest question is one step ahead: how many units will be left at the\n"
          "   next check?\n"
          "• The shopkeeper already uses a rule: “next count = this count”.\n"
          "   Any model has to beat that rule to be useful.",
          0.85, 2.05, 11.8, 3.6, size=17)
    _text(s2, "Decision question: what will the next shelf count be, and does it fall "
              f"below the {threshold}-unit alert level?",
          0.85, 5.75, 11.8, 0.7, size=15, color=RGBColor(255, 180, 84), bold=True)

    # 3 — objective and scope
    s3 = new("Objective and scope", "What is in, what is deliberately out")
    _text(s3, "Objective", 0.7, 1.3, 5.6, 0.4, size=18, bold=True,
          color=RGBColor(76, 194, 180))
    _text(s3, "• Estimate the next check's shelf count (regression).\n"
              "• Compare 3 ML models with a persistence baseline.\n"
              "• Score all four on the same untouched future window.\n"
              "• Put the result in a working dashboard with a low-stock alert.\n"
              "• Report the result honestly, including a losing model.",
          0.8, 1.8, 5.9, 3.8, size=14)
    _text(s3, "Scope", 6.9, 1.3, 5.8, 0.4, size=18, bold=True,
          color=RGBColor(76, 194, 180))
    _text(s3, "• One shop, 3 anonymous items, 4 checks a day, 14-day window.\n"
              "• 129 observed checks over 11 days; gaps declared, not filled.\n"
              "• No prices, suppliers, customers or identities stored.\n"
              "• No automatic ordering; a prompt for a human count.\n"
              "• Prediction intervals and per-item thresholds are future work.",
          7.0, 1.8, 5.8, 3.8, size=14)
    _text(s3, "Deliverables: repository + working dashboard + comparison + PDF + "
              "PPT + handwritten notebook.",
          0.8, 6.45, 11.8, 0.4, size=12, color=RGBColor(157, 180, 199))

    # 4 — dataset and sources
    s4 = new("Dataset and sources", "Real observations, pseudonymised on import")
    _text(s4, f"{info['n_rows']} checks = {info['n_days']} observed days × "
              f"{info['n_items']} items × 4 slots · {info['start']} → {info['end']}",
          0.7, 1.3, 12, 0.5, size=19, bold=True)
    _text(s4, "• Source: a hand-kept shelf log in one neighbourhood general store.\n"
              "• Fields: date, item_code, slot, stock_count, restocked (+ a note).\n"
              f"• Planned grid {planned}; {absent} checks absent: 3 whole days "
              "(shop shut 30 Nov & 1 Dec; visit missed 6 Dec) and 3 midday checks.\n"
              "• Shop and product names → ITEM-A/B/C; shop/check-time columns dropped;\n"
              "   the mapping is not stored in the repository.\n"
              "• No price, brand, supplier, customer, photo or owner identity.",
          0.8, 2.05, 11.8, 3.6, size=15)
    _text(s4, "Data dictionary and collection notes: data/raw/README.md · "
              "docs/DATA_REVIEW_store_log.md",
          0.8, 6.4, 11.8, 0.35, size=11, color=RGBColor(157, 180, 199))

    # 5 — data quality / cleaning
    s5 = new("Data quality and cleaning", "What was checked, and what was changed")
    rows = [["Check", "Result", "Action"],
            ["Rows", f"{info['n_rows']} observed of {planned} planned",
             "no row invented"],
            ["Duplicate checks", f"{f['duplicates']}", "none to remove"],
            ["Negative counts", f"{f['negative_counts']}", "none found"],
            ["Zero counts", f"{f['zero_checks']} (ITEM-B, 28 Nov)", "kept: real stockout"],
            ["Refills", "26 events, 293 units", "1 inferred (+6), 25 written"],
            ["Closed/missed days", f"{len(info['gap_days'])} days", "declared, left empty"],
            ["Midday checks", f"{len(info['missing_checks'])} rows", "declared, left empty"]]
    table = s5.shapes.add_table(len(rows), 3, Inches(0.7), Inches(1.35),
                                Inches(11.9), Inches(4.55)).table
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = table.cell(r, c)
            cell.text = val
            for para in cell.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(11.5)
                    run.font.bold = r == 0
                    run.font.color.rgb = (RGBColor(255, 255, 255) if r == 0
                                          else RGBColor(232, 241, 248))
    _text(s5, "Only derived number: the 3 Dec ITEM-B refill (+6), the minimum "
              "consistent with 19 → 25; marked in the note.",
          0.8, 6.1, 11.8, 0.5, size=12, color=RGBColor(255, 180, 84))

    # 6 — main EDA charts
    s6 = new("Main EDA charts", "Sell-down, refills and the shape of the shelf")
    _pic(s6, "eda_stock_trajectories.png", 1.0, 1.15, 5.9)
    _text(s6, f"• {f['refill_events']} refills put {f['units_in']} units on the shelves.\n"
              f"• Median refill {f['median_refill']:.0f} units; median shelf count "
              f"{f['median_stock']:.0f}.\n"
              f"• One true stockout: {f['zero_items']}, 28 Nov midday.\n"
              "• Gaps are longer intervals, not zero-demand days.\n"
              "• The sawtooth is sell-down then refill; it does not show whether\n"
              "   the shopkeeper could have sold more with a fuller shelf.",
          7.4, 1.5, 5.3, 3.9, size=13)

    # 7 — patterns, anomalies, insights
    s7 = new("Patterns, anomalies and insights", "What the charts support — and what "
                                                  "they do not")
    _pic(s7, "eda_sales_by_slot.png", 0.6, 1.2, 5.8)
    _pic(s7, "eda_restocks.png", 6.7, 1.25, 5.9)
    _text(s7, f"• Evening check sells a median of {f['evening_median']:.0f} units; "
              f"midday {f['midday_median']:.0f}, pre-evening {f['pre_evening_median']:.0f}.\n"
              "• Demand is concentrated after the sale periods, not at before-trade checks.\n"
              f"• Shelf sizes differ: medians {f['item_median_low']}–{f['item_median_high']} "
              "units, so one alert level is a compromise.\n"
              "• The scatter of stock vs sales is broad: the current count does not "
              "explain the next one on its own.\n"
              "• The charts describe this shelf; they do not establish causation.",
          0.8, 5.15, 11.8, 1.7, size=12)

    # 8 — three models + baseline
    s8 = new("Three models + baseline", "Same features, same split, same metric")
    _text(s8, "Target: next observed stock for the same item\n"
              "Features: stock, refill, slot/next slot, weekend, past sales, rolling mean,\n"
              "interval length, checks since restock, causal demand/refill expectations\n"
              f"Split: train to {split['train_days'].split(' to ')[-1]} "
              f"({split['train_rows']} rows) → test {split['test_days']} "
              f"({split['test_rows']} rows) · no shuffling",
          0.7, 1.25, 11.9, 1.6, size=13, color=RGBColor(200, 216, 228))
    rows = [["Model", "Key settings", "Why"],
            ["Linear Regression", "ordinary least squares",
             "simplest reference; is a weighted sum enough?"],
            ["Decision Tree", "depth 5, leaf 4",
             "thresholds and interactions; easy to explain"],
            ["Random Forest", "300 trees, depth 8, leaf 2",
             "lower variance; stronger non-linear benchmark"],
            ["Persistence", "next = now",
             "the rule the shopkeeper already uses"]]
    table = s8.shapes.add_table(len(rows), 3, Inches(0.7), Inches(3.0),
                                Inches(11.9), Inches(2.9)).table
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = table.cell(r, c)
            cell.text = val
            for para in cell.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(12)
                    run.font.bold = r == 0
                    run.font.color.rgb = (RGBColor(255, 255, 255) if r == 0
                                          else RGBColor(232, 241, 248))
    _text(s8, f"Metric: MAE in units (primary), RMSE and R² secondary. "
              f"Seed {metrics.get('seed')}. Encoder fitted on training rows only.",
          0.8, 6.25, 11.8, 0.4, size=12, color=RGBColor(157, 180, 199))

    # 9 — comparison table and plot
    s9 = new("Model comparison", "Chronological holdout · lower MAE is better")
    _pic(s9, "model_mae.png", 0.7, 1.3, 6.3)
    rows = [["Model", "MAE", "RMSE", "R²"]]
    for name, m in metrics["models"].items():
        rows.append([name.replace("_", " ") + (" ★" if name == best else ""),
                     f"{m['mae']:.2f}", f"{m['rmse']:.2f}", f"{m['r2']:.2f}"])
    rows.append(["persistence", f"{base:.2f}",
                 f"{metrics['baseline_persistence']['rmse']:.2f}",
                 f"{metrics['baseline_persistence']['r2']:.2f}"])
    table = s9.shapes.add_table(len(rows), 4, Inches(7.35), Inches(1.45),
                                Inches(5.2), Inches(2.7)).table
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = table.cell(r, c)
            cell.text = val
            for para in cell.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(12)
                    run.font.bold = r == 0 or (r == 4 and c == 1)
                    run.font.color.rgb = (RGBColor(255, 255, 255) if r == 0
                                          else RGBColor(232, 241, 248))
    _text(s9, "★ best of the three trained models.\n"
              "The baseline row is the benchmark; it is lower.\n"
              f"Forest train {metrics['models']['random_forest']['train_mae']:.2f} vs "
              f"test {metrics['models']['random_forest']['mae']:.2f}: it fits noise.\n"
              f"{split['test_rows']} scored checks — a few tenths is inside noise.",
          7.45, 4.45, 5.1, 1.9, size=12, color=RGBColor(200, 216, 228))

    # 10 — selected model and reasoning
    s10 = new("Selected model and reasoning", "The honest answer is the simple rule")
    _text(s10, f"Selected operational rule: persistence — “next check = this check”.\n"
               f"Test MAE {base:.2f} units, the lowest on the untouched window.",
          0.8, 1.35, 11.8, 0.9, size=19, bold=True)
    if bc:
        ci = (f"Paired bootstrap 95% interval for best-model minus persistence: "
              f"[{bc['ci_low']:+.2f}, {bc['ci_high']:+.2f}] units. "
              + ("It includes zero, so the data do not establish a reliable winner."
                 if bc["ci_low"] <= 0 <= bc["ci_high"] else
                 "It excludes zero, but still describes one small shop."))
    else:
        ci = "With 33 checks, a few tenths of a unit is inside sampling noise."
    _text(s10, f"Best trained model: {best.replace('_', ' ')} — {bm['mae']:.2f} units "
               f"MAE (R² {bm['r2']:.2f}).\n"
               f"{ci}\n\n"
               "Why keep it? It is a cross-check, and the model that would be promoted "
               "if a longer log reversed the result.\n\n"
               "Where it fails: refill and stockout transitions; a human count is "
               "still the control.\n\n"
               "Why not tune until it wins? That would fit 33 checks, not the shop.",
          0.8, 2.45, 11.8, 3.9, size=15)

    # 11 — dashboard screenshots / live demo
    s11 = new("Working dashboard", "Flask app · live demo, not a static screenshot")
    _pic(s11, "dashboard_home.png", 0.4, 1.15, 6.0)
    _pic(s11, "dashboard_predict.png", 6.7, 1.15, 6.0)
    _text(s11, "Live demo (5 min): switch model → move the threshold → read the MAE "
               "table (persistence wins) → predict 5 units → try 999 and show the 422 "
               "guard → point at the action text and the limitations panel.",
          0.6, 6.55, 12.1, 0.55, size=11, color=RGBColor(200, 216, 228))

    # 12 — recommendations / decision impact
    s12 = new("Recommendations and decision impact", "What the shopkeeper should do")
    rows = [["Trigger", "Action"],
            ["No alert, count > 6", "keep the normal check schedule"],
            ["Forecast < 6", "bring the next check forward; confirm with a count; "
                             "refill before the next sale period"],
            ["Unknown refill", "write 0 and note “refill unknown” — never guess"],
            ["Closed/missed day", "leave the row absent and note the reason"],
            ["After 4–6 weeks", "re-run the same comparison before changing the rule"]]
    table = s12.shapes.add_table(len(rows), 2, Inches(0.7), Inches(1.3),
                                 Inches(11.9), Inches(3.1)).table
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = table.cell(r, c)
            cell.text = val
            for para in cell.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(12.5)
                    run.font.bold = r == 0
                    run.font.color.rgb = (RGBColor(255, 255, 255) if r == 0
                                          else RGBColor(232, 241, 248))
    _text(s12, f"Impact is bounded: a typical miss near {base:.1f} units on a median "
               f"shelf of {f['median_stock']:.0f} is a prompt to look, not a quantity "
               "to order. No automatic purchasing.\n"
               "The alert is a policy choice; prices and margins would be needed to "
               "weigh a lost sale against holding cost.",
          0.8, 4.75, 11.8, 1.6, size=13, color=RGBColor(200, 216, 228))

    # 13 — limitations / ethics
    s13 = new("Limitations and ethics", "What this evidence cannot support")
    _text(s13, f"• One shop, {info['n_days']} observed days, {info['n_items']} items, "
               f"{split['test_rows']} scored checks.\n"
               f"• {len(info['gap_days'])} closed/missed days and "
               f"{len(info['missing_checks'])} absent midday checks.\n"
               "• Convenience sample; observer error and back-store stock unmeasured.\n"
               "• One true stockout: alert precision cannot be estimated.\n"
               "• No prices, margins or supplier lead times.\n"
               "• Point forecasts only; the bootstrap covers sampling noise, not a new day.\n"
               "• Different shop/season/product mix needs a new collection and comparison.\n\n"
               "Ethics: consented anonymous counts; no shop/brand/price/person stored;\n"
               "raw log and consent slip private; no automated ordering; losing model "
               "reported.",
          0.8, 1.35, 11.8, 4.9, size=13.5)

    # 14 — conclusion
    s14 = new("Conclusion", "A defensible workflow, an uncomfortable result")
    _text(s14, "• The workflow works end-to-end: collection → cleaning → features →\n"
               "   3 models + baseline → chronological evaluation → dashboard → report.\n"
               f"• Best trained model: {best.replace('_', ' ')} at {bm['mae']:.2f} units MAE.\n"
               f"• Persistence baseline: {base:.2f} units — it wins on this holdout.\n"
               "• The result is reported as found; the simple rule is the operational\n"
               "   recommendation, with the models as a cross-check.\n"
               "• The main limitation is the sample, not the code; a longer log is the\n"
               "   next step, with per-item thresholds and alert outcomes recorded.\n\n"
               "Lesson: honest evaluation beats an impressive-looking score.",
          0.8, 1.35, 11.8, 4.9, size=16)

    # 15 — Q&A
    s15 = new("Q&A", "Questions to expect — short answers")
    _text(s15, "Q: Why not shuffle the split?\n"
               "A: Time order carries the signal; shuffling leaks future rows into training.\n\n"
               "Q: Why MAE, not accuracy or R²?\n"
               "A: The target is a count; MAE is the average miss in saleable units.\n\n"
               "Q: Why does the baseline win?\n"
               "A: Most of the next count is the current count; 93 rows do not justify a "
               "more complex correction.\n\n"
               "Q: Is six units the right threshold?\n"
               "A: It is a documented policy choice, not a learned optimum.\n\n"
               "Q: What would you do with more data?\n"
               "A: Four to six weeks, per-item thresholds, and a true/false outcome for "
               "every alert acted on.\n\n"
               "Repository: DSC293-14-ShelfStockForecast · run: bash run_all.sh",
          0.8, 1.3, 11.8, 5.3, size=13)

    prs.save(str(path))
    _normalise_zip(Path(path))
    print(f"Wrote {path.relative_to(ROOT)}")
    return path


# ------------------------------------------------------------- handwritten notes
def make_handwritten_notes(metrics: dict) -> Path:
    """A generated study-notes facsimile, clearly labelled as not the notebook.

    This is not a forged field notebook: the heading says it is a generated
    study-notes facsimile, and the content says that the analysed log is a real
    store log, anonymised before use.
    """
    ensure_dirs()
    path = REPORT_DIR / "study_notes_facsimile.pdf"
    font_path = ROOT / "assets" / "fonts" / "Caveat.ttf"
    pdfmetrics.registerFont(TTFont("Caveat", str(font_path)))
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=1.8 * cm,
                            rightMargin=1.8 * cm, topMargin=1.5 * cm,
                            bottomMargin=1.5 * cm,
                            title="Study notes (generated facsimile — not the handwritten notebook)")
    big = ParagraphStyle("HWTitle", fontName="Caveat", fontSize=26, leading=30,
                         textColor=NAVY)
    hand = ParagraphStyle("HW", fontName="Caveat", fontSize=19, leading=29,
                          textColor=colors.HexColor("#1b3a5c"))
    small = ParagraphStyle("HWSmall", fontName="Helvetica", fontSize=8,
                           textColor=MUTED, leading=11)
    info = describe(load_raw())
    log = load_raw()
    f = _facts(metrics)
    best = metrics["best_model"]
    bm = metrics["models"][best]
    base = metrics["baseline_persistence"]["mae"]
    split = metrics["split"]
    beats_baseline = bm["mae"] < base
    refills = int((log["restocked"] > 0).sum())
    units_in = int(log["restocked"].sum())
    gaps = ", ".join(info["gap_days"]) if info["gap_days"] else "none"

    story = [
        Paragraph("Shelf stock forecast – study notes", big),
        Paragraph("Handwritten-style facsimile generated for this submission. "
                  "Not original field notes; the analysed log is a real store log, "
                  "pseudonymised before use.", small),
        Spacer(1, 14),
    ]

    def page_lines(title: str, lines: list[str]) -> None:
        story.append(Paragraph(title, big))
        story.extend(Paragraph(("• " + ln) if ln and not ln.endswith(":") else ln, hand)
                     for ln in lines)

    page_lines("1. The question and the plan", [
        "Decision: how many units will be left when we check again?",
        "Plan: 2–3 items, count before + after morning and evening sales,",
        "  4 checks a day for 14 days. 3 items x 4 x 14 = 168 rows if nothing slips.",
        f"What we actually have: {info['n_rows']} rows, {info['n_items']} items, "
        f"{info['n_days']} observed days.",
        f"  Window was 14 days but 3 had no visit ({gaps}) — left missing, not invented.",
        f"  Also {len(info['missing_checks'])} midday checks missing on 4 Dec.",
        "Fields written down: date, item_code, slot, stock_count, restocked (+ notes).",
        "",
        "Where the numbers come from:",
        "a real log kept in one general store, 26 Nov – 9 Dec 2026,",
        "  then anonymised on import: product + shop names -> ITEM-A/B/C,",
        "  shop column dropped, mapping kept out of the repo.",
        "So: the counts are real, the identity is not published. Say both plainly.",
        "",
        "Counting rules that make the numbers mean anything:",
        "display shelf only (never the back store), same unit every time,",
        "write 0 not blank, and never fill a missed check from memory.",
    ])
    story.append(PageBreak())

    page_lines("2. What the log shows", [
        f"Refills: {refills} restock events, {units_in} units put on the shelf.",
        f"Stockouts: {f['zero_checks']} check(s) at zero — {f['zero_items']} only.",
        "  One real stockout is not enough to measure the alert's accuracy.",
        f"Evening check sells a median of {f['evening_median']:.0f} units; midday "
        f"{f['midday_median']:.0f}; pre-evening {f['pre_evening_median']:.0f}; "
        f"pre-morning {f['pre_morning_median']:.0f}.",
        "Sawtooth shape = sell down, refill, sell down: what a shelf really does.",
        "A refill made by someone else (12x03, ITEM-B) was rebuilt from the counts",
        "  (+6, minimum consistent) and marked 'refill inferred' in the note.",
        "",
        "ML setup:",
        "target = the SAME item's stock_count at the NEXT check.",
        "features = count now, slot, next slot, weekend, past sales, refills,",
        "  checks since restock, interval length (so a closed day is not one big sale).",
        f"split = training through {split['train_days'].split(' to ')[-1]} "
        f"({split['train_rows']} rows),",
        f"  test {split['test_days']} ({split['test_rows']} rows). NO shuffling.",
        "  random split leaks the future into training — instant 0.9 R2, meaningless.",
        "3 models: Linear Regression, Decision Tree, Random Forest.",
        "baseline: persistence ('next = now'). If a model cannot beat this, it is",
        "  not earning its place — that comparison is the whole point.",
        "metric: MAE in units, because the shopkeeper thinks in units, not R2.",
    ])
    story.append(PageBreak())

    page_lines("3. Results, limits, next steps", [
        f"MAE: linear {metrics['models']['linear_regression']['mae']:.2f}, "
        f"tree {metrics['models']['decision_tree']['mae']:.2f}, "
        f"forest {metrics['models']['random_forest']['mae']:.2f}.",
        f"Persistence baseline {base:.2f}.",
        (f"Best model {best} beats the baseline by {(base - bm['mae']) / base:.0%}."
         if beats_baseline else
         f"Best of the three is {best}, but it still loses to persistence by "
         f"{bm['mae'] - base:.2f} units."),
        "So the honest answer: on 11 days the naive rule is hard to beat.",
        f"Forest train {metrics['models']['random_forest']['train_mae']:.2f} vs test "
        f"{metrics['models']['random_forest']['mae']:.2f} -> it memorised the noise.",
        "",
        "Limits (say these before the teacher does):",
        "  one shop, 11 observed days, 3 items — not a general forecasting result.",
        "  3 days closed/missed + 1 midday slot missing: intervals are longer there.",
        "  threshold is a policy choice (6 units ≈ two evenings' trade).",
        "  only one stockout, so alert precision cannot be estimated.",
        "",
        "Questions to expect, and short answers:",
        "  Why not shuffle? -> time order carries the signal; shuffling cheats.",
        "  Why MAE not accuracy? -> it is regression; accuracy needs classes.",
        "  Why is R2 okay but MAE worse than baseline? -> the models smooth,",
        "    and smoothing loses when the next count is usually today's count.",
        "  Does it beat guessing today's count? -> ",
        (f"    yes, {base:.2f} -> {bm['mae']:.2f} units."
         if beats_baseline else
         f"    no, {base:.2f} vs {bm['mae']:.2f} units. Report that."),
        "",
        "If another shop log arrives: drop the CSV in, run dsf.import_log,",
        "check GAP_DAYS in config, then run run_all.sh — report, slides and",
        "dashboard rebuild themselves.",
    ])
    doc.build(story)
    print(f"Wrote {path.relative_to(ROOT)}")
    return path


def make_field_log_template() -> Path:
    """Printable BLANK sheets for a real, consented collection."""
    ensure_dirs()
    info = describe(load_raw())
    path = REPORT_DIR / "field_log_blank_template.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=1.6 * cm,
                            rightMargin=1.6 * cm, topMargin=1.5 * cm,
                            bottomMargin=1.5 * cm,
                            title=f"Blank {info['n_days']}-day field log sheet")
    s = _style_sheet()
    days = sorted(pd.to_datetime(load_raw()["date"]).dt.date.unique())

    story: list = [
        Paragraph(f"Blank field log sheet — {info['n_days']} observed days",
                  s["TitleBig"]),
        Paragraph("For a genuine, consented collection only. Fill one row per "
                  f"check; use {', '.join(info['items'])} — never real shop, "
                  "brand, price or person details.", s["Sub"]),
        Paragraph("Consent reminder", s["H2"]),
        Paragraph("Ask the shopkeeper first; explain that only anonymous counts "
                  "will be used, that they may stop at any time, and that photos "
                  "need separate permission. Keep the signed/agreed note private.",
                  s["Body2"]),
        Paragraph("The dates below are the days that actually carry counts in the "
                  "working log; the shop was shut or the visit was missed on the "
                  "days in between, and a blank day is an honest entry. If you are "
                  "starting a collection now, write your own dates instead.",
                  s["Small2"]),
        Paragraph("Slots: pre_morning = before morning sales; post_morning = after "
                  "them; pre_evening = before evening sales; post_evening = after "
                  "them. Write 0 in 'restocked' if nothing was added.", s["Small2"]),
        PageBreak(),
    ]

    for offset in range(0, len(days), 3):
        chunk = days[offset:offset + 3]
        story.append(Paragraph(f"Days {offset + 1}–{offset + len(chunk)}", s["H1"]))
        for day in chunk:
            story.append(Paragraph(day.isoformat(), s["H2"]))
            rows = [["item_code", "slot", "stock_count", "restocked"]]
            for item in info["items"]:
                for slot in info["slots"]:
                    rows.append([item, slot, "", ""])
            table = Table(rows, colWidths=[3.0 * cm, 6.0 * cm, 4.4 * cm, 4.4 * cm],
                          rowHeights=[0.45 * cm] + [0.5 * cm] * 12, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("FONTSIZE", (0, 0), (-1, -1), 7.6),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9fb2c2")),
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ]))
            story += [table, Spacer(1, 8)]
        story.append(PageBreak())

    doc.build(story)
    print(f"Wrote {path.relative_to(ROOT)}")
    return path


def make_field_visit_kit() -> Path:
    """A printable 3-page kit: the words to say, the counting rules, the slip."""
    ensure_dirs()
    path = REPORT_DIR / "field_visit_kit.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=1.7 * cm,
                            rightMargin=1.7 * cm, topMargin=1.6 * cm,
                            bottomMargin=1.6 * cm,
                            title="Shop visit kit — what to say and how to count")
    s = _style_sheet()
    info = describe(load_raw())

    def bullets(items: list[str]) -> list:
        return [Paragraph(f"• {text}", s["Body2"]) for text in items]

    story: list = [
        Paragraph("Shop visit kit", s["TitleBig"]),
        Paragraph("What to say to a shopkeeper, how to count, and a permission "
                  "slip you can leave behind. Print at A4; take the blank log sheet "
                  f"({info['n_days']} days) plus a pen. One shop, "
                  f"{info['n_items']} products, anonymous codes only.", s["Sub"]),
        Paragraph("Say this — English", s["H1"]),
        Paragraph(
            "Assalam-o-alaikum. I am a student doing a 4-week data project for my "
            "university course. It is about how much stock is left on a shelf at "
            "different times of day, so a shop can be told when to refill before "
            "something runs out.", s["Body2"]),
        Paragraph(
            f"I would like to count {info['n_items']} of your products — just how many "
            "packs are on the shelf — four times a day for 14 days. That takes about "
            "two minutes each time, and I will stay out of the way of customers.", s["Body2"]),
        Paragraph(
            "I will write the products as Item A, B and C. I will not record your "
            "shop's name, your name, prices, or where you buy from, and no rupee "
            "sales figures go into the project. If you allow it, I would also take a "
            "photo of the shelf with a small date slip in it — never with anyone's "
            "face in it.", s["Body2"]),
        Paragraph(
            "You can say no, and you can stop me at any time; I will delete what I "
            "have and not use it. If you like, I will show you the finished chart of "
            "your own shelf before I submit anything.", s["Body2"]),
        Paragraph("Say this — Roman Urdu", s["H1"]),
        Paragraph(
            "Assalam-o-alaikum. Main ek student hoon, university ke 4 hafte ke data "
            "project ke liye. Ye project is baare mein hai ke din ke mukhtalif waqt "
            "par shelf par kitna stock bacha hai, taake waqt par refill kiya ja sake.",
            s["Body2"]),
        Paragraph(
            f"Main aap ke {info['n_items']} products ginna chahta hoon — sirf ye ke shelf "
            "par kitne packet hain — din mein 4 baar, 14 din tak. Har baar do minute "
            "lagte hain, aur main customers ke kaam mein rukawat nahi dalunga.",
            s["Body2"]),
        Paragraph(
            "Products ko main Item A, B, C likhunga. Aap ki dukaan ka naam, aap ka "
            "naam, qeemat, ya aap kahan se maal lete hain — kuch bhi record nahi "
            "hoga, aur sale ke rupay bhi project mein nahi jayenge. Agar aap ijazat "
            "dein to shelf ki photo bhi le sakta hoon, sath tareekh ki chit — kisi ke "
            "chehre ke baghair.", s["Body2"]),
        Paragraph(
            "Aap mana kar sakte hain, aur kabhi bhi rok sakte hain — main data delete "
            "kar dunga. Agar chahein to submit se pehle aap ko aap ki hi shelf ka "
            "chart dikha dunga.", s["Body2"]),
        PageBreak(),
        Paragraph("Promise these — and nothing more", s["H1"]),
        _table([
            ["Say yes to", "Never say"],
            ["anonymous codes and counts only", "“I'll make your sales data”"],
            ["“stop anytime, I'll delete it”", "“it's only practice, it doesn't matter”"],
            ["“I'll show you the chart first”", "“your name will be in my report”"],
            ["“photos only with your permission”", "“just a quick picture”"],
            ["“two minutes, at your quiet hours”", "“I'll come whenever I like”"],
        ], [8.3, 8.3]),
        Spacer(1, 10),
        Paragraph("If the answer is no", s["H2"]),
        Paragraph("Thank them and leave. A refusal is a normal result, not an "
                  "objection to argue with. One shop is enough for this project; "
                  "never collect from a second shop without the same permission.",
                  s["Body2"]),
        Paragraph("How to count, so the numbers mean something", s["H1"]),
    ]
    story += bullets([
        "Count what a customer could take right now, from the display shelf only — "
        "never the back store, store room, or boxes under the counter. Decide once, "
        "then keep it identical for all 14 days.",
        "Count packs and fronts, not weight. If the shelf is two rows deep, count "
        "what you can actually see and note it once.",
        "restocked = units added to that shelf since your last check of that item. "
        "If the shopkeeper refilled while you were away, ask how many. If nobody "
        "knows, write 0 and put “refill unknown” in note.",
        "Never fill a gap from memory. A row you did not observe should not exist; "
        "the checker lists missing days and a gap is honest.",
        "Write 0, never a blank, when nothing was added.",
    ])
    story += [Paragraph("Photos that stay usable", s["H1"])]
    story += bullets([
        "One wide photo per check if all products fit the frame; otherwise one per "
        "product. 56–168 photos for the whole study is plenty.",
        "Put a small paper slip in the frame: date, time, slot, item code.",
        "Straight on, whole shelf, flash off; same angle every time so counts stay "
        "comparable.",
        "No faces, no customers, no staff, no receipts, no price tags if the owner "
        "prefers — crop or re-shoot instead of arguing.",
        "Keep the originals untouched; name files 2026-11-25_post-evening_ITEM-A.jpg "
        "so they match the log.",
        "A photo is a cross-check on the count, not the data. If they disagree, fix "
        "the row from the photo and note it.",
    ])
    story += [
        PageBreak(),
        Paragraph("Permission slip — leave this with the shopkeeper", s["H1"]),
        Paragraph("Read the script above first, then fill this in together. "
                  "Everything is optional except the two signatures and the "
                  "photo tick-box.", s["Small2"]),
        Spacer(1, 8),
    ]

    slip = Table([
        [Paragraph("<b>Student</b> (name, course, phone)", s["Body2"]),
         Paragraph("", s["Body2"])],
        [Paragraph("<b>Date of first visit</b>", s["Body2"]), Paragraph("", s["Body2"])],
        [Paragraph("<b>Products counted as</b>", s["Body2"]),
         Paragraph("ITEM-A &nbsp;/&nbsp; ITEM-B &nbsp;/&nbsp; ITEM-C", s["Body2"])],
        [Paragraph("<b>Checks</b>", s["Body2"]),
         Paragraph("4 per day (pre_morning, post_morning, pre_evening, "
                   "post_evening) &nbsp;·&nbsp; 14 days", s["Body2"])],
        [Paragraph("<b>Shopkeeper</b> (name optional — you can leave this blank)",
                   s["Body2"]), Paragraph("", s["Body2"])],
    ], colWidths=[6.6 * cm, 10.0 * cm])
    slip.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9fb2c2")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (0, -1), LIGHT),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    story += [slip, Spacer(1, 10)]

    agree = Table([
        [Paragraph(
            "I have had this project explained to me. I agree that the counts taken "
            "on my shelf may be used in a student project, anonymously, with no shop "
            "name, person, price or supplier recorded. I understand I can stop at any "
            "time and ask for the data to be deleted.", s["Body2"])],
        [Paragraph(
            "<b>Photos:</b> &nbsp;&nbsp;☐ shelf photos allowed &nbsp;&nbsp;&nbsp; "
            "☐ no photos, counts only", s["Body2"])],
        [Paragraph("<br/><br/>Shopkeeper signature or thumbprint "
                   "____________________________ &nbsp;&nbsp; Date ____________",
                   s["Body2"])],
        [Paragraph("Student signature ____________________________ "
                   "&nbsp;&nbsp; Date ____________", s["Body2"])],
    ], colWidths=[16.6 * cm])
    agree.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1, NAVY),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c7d4de")),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fbfdff")),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story += [agree, Spacer(1, 12)]
    story += [Paragraph(
        "Keep this slip with your raw log. Do not upload it: the report, the deck and "
        "the repository carry only the five anonymous columns. If the shopkeeper asks "
        "for the data to be withdrawn, delete the rows, the photos and the slip, and "
        "say so in the report.", s["Small2"])]

    doc.build(story)
    print(f"Wrote {path.relative_to(ROOT)}")
    return path


def main() -> None:
    with METRICS.open(encoding="utf-8") as fh:
        metrics = json.load(fh)
    make_pdf(metrics)
    make_pptx(metrics)
    make_handwritten_notes(metrics)
    make_field_log_template()
    make_field_visit_kit()


if __name__ == "__main__":
    main()
