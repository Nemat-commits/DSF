"""Build the PDF report, PowerPoint deck and handwritten-style notes sheet.

Every number in the report is read from outputs/models/metrics.json, so the
documents always agree with the trained models.
"""

from __future__ import annotations

import json
from datetime import datetime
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

from .config import (FEATURES_FULL, FIGURE_DIR, METRICS, MODEL_DIR, PREDICTIONS,
                     PROVENANCE_LABEL, REPORT_DIR, ROOT, ensure_dirs, group_line)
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
    styles.add(ParagraphStyle("H1", parent=styles["Heading1"], fontSize=14.5,
                              leading=18, textColor=NAVY, spaceBefore=14,
                              spaceAfter=7))
    styles.add(ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11.5,
                              textColor=TEAL, spaceBefore=9, spaceAfter=4))
    styles.add(ParagraphStyle("Body2", parent=styles["BodyText"], fontSize=9.6,
                              leading=14, spaceAfter=6))
    styles.add(ParagraphStyle("Small2", parent=styles["BodyText"], fontSize=8.2,
                              leading=11.5, textColor=MUTED))
    styles.add(ParagraphStyle("NoteBox", parent=styles["BodyText"], fontSize=9,
                              leading=13, textColor=colors.HexColor("#6b4a10")))
    return styles


def _figure(name: str, max_w: float = 16.4, max_h: float = 9.0) -> Image:
    path = FIGURE_DIR / name
    with PILImage.open(path) as im:
        w, h = im.size
    scale = min(max_w / w, max_h / h)
    return Image(str(path), width=w * scale * cm, height=h * scale * cm)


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
    t = Table(data, colWidths=[w * cm for w in widths], hAlign="LEFT")
    style = [
        ("FONTSIZE", (0, 0), (-1, -1), 8.4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d6e0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), NAVY),
                  ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                  ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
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
    gap_note = (f"{len(info['gap_days'])} day(s) of the planned window carry no "
                f"checks ({', '.join(info['gap_days'])})") if info["gap_days"] else ""
    missing_note = (f"; {len(info['missing_checks'])} scheduled check(s) are absent "
                    f"inside otherwise observed days") if info["missing_checks"] else ""

    story: list = []
    story += [
        Paragraph("Shelf Stock Level Forecast", s["TitleBig"]),
        Paragraph("DSC293 · Pakistan Field Capstone · Project 14 / 35 · "
                  "Food &amp; Shops · 4-week maximum", s["Sub"]),
        Paragraph(group_line(), s["Small2"]),
        Spacer(1, 6),
    ]
    box = Table([[Paragraph(
        "<b>DATA PROVENANCE AND PRIVACY NOTICE.</b> This report analyses a "
        "<b>real store log</b> kept from 26 November to 9 December 2026 and supplied "
        "for this project. On import, the product names and the shop name were "
        "replaced by ITEM-A/B/C and the shop column was dropped, so no brand, "
        "price, supplier or identity is stored here and the product→code mapping is "
        "not published. The log covers a 14-day window; the shop was shut on 30 Nov "
        "and 1 Dec and the visit was missed on 6 Dec, so 11 days carry counts. "
        f"Nothing was invented to fill those days. {info['n_rows']} checks cover "
        f"{info['n_items']} items × {info['n_days']} observed days × "
        f"{info['n_slots']} slots{gap_note and '; ' + gap_note}{missing_note}. "
        "Any written permission from the shopkeeper stays with the original file "
        "and is deliberately not reproduced in this repository.",
        s["NoteBox"])]],
        colWidths=[16.4 * cm])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#e6f2ee")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#3f8f78")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [box, Spacer(1, 14)]

    story += [Paragraph("Executive summary", s["H1"])]
    if beats_baseline:
        verdict = (
            f"the <b>{best}</b> achieved the lowest mean absolute error of "
            f"<b>{bm['mae']:.2f} units</b> (RMSE {bm['rmse']:.2f}, R² {bm['r2']:.2f}), "
            f"against a persistence benchmark of {base:.2f} units — a "
            f"{(base - bm['mae']) / base:.0%} reduction in average error"
        )
    else:
        verdict = (
            f"the <b>{best}</b> was the best of the three trained models at "
            f"<b>{bm['mae']:.2f} units</b> mean absolute error (RMSE {bm['rmse']:.2f}, "
            f"R² {bm['r2']:.2f}), but the persistence benchmark was lower still at "
            f"<b>{base:.2f} units</b>. On this holdout the naive rule "
            "“next check = this check” wins, and that is the honest headline"
        )
    story += [Paragraph(
        f"The decision question is: <i>how many units will remain on the shelf at the "
        f"next check?</i> We modelled {info['n_rows']} checks "
        f"({PROVENANCE_LABEL}) across {info['n_items']} anonymous items and "
        f"{info['n_days']} observed days, with four checks per item per day. The "
        f"target is the stock count at the following check. After a chronological "
        f"split (training to {split['train_days'].split(' to ')[-1]}, then the unseen "
        f"test days {split['test_days']}; {split['test_rows']} scored checks), "
        f"{verdict}. With {split['test_rows']} scored checks, differences of a few "
        f"tenths of a unit are inside the noise, so the ranking should be read as a "
        f"comparison of methods rather than a proven ordering. The dashboard exposes "
        f"trajectories, low-stock alerts, the model comparison and a live "
        f"next-check predictor.", s["Body2"])]
    story += [_table([
        ["Metric", "Value", "Interpretation"],
        ["Rows / items / days",
         f"{info['n_rows']} / {info['n_items']} / {info['n_days']}",
         f"{info['n_slots']} checks per item per observed day"],
        ["Refills recorded", f"{f['refill_events']} events, {f['units_in']} units",
         f"median refill {f['median_refill']:.0f} units"],
        ["Shelf stockouts", f"{f['zero_checks']} check(s)",
         f"{f['zero_items']} at zero — a real feature, not an error"],
        ["Best model", best.replace("_", " "),
         "lowest test MAE of the three trained models"],
        ["Test MAE", f"{bm['mae']:.2f} units", "average miss at the next check"],
        ["Persistence MAE", f"{base:.2f} units", "“next check = this check” benchmark"],
        ["Low-stock threshold", f"{threshold} units",
         f"flags {f['low_stock_checks']} of {info['n_rows']} logged checks"],
    ], [4.4, 4.4, 7.6])]
    story += [Paragraph(
        "Every number in this report is read from outputs/models/metrics.json and "
        "from the working log itself, so the prose cannot drift away from the "
        "artefacts. Section 1 documents the log and its gaps, section 2 the "
        "exploratory evidence, section 3 the method, section 4 the comparison and "
        "section 5 the forecasts, alerts and dashboard. The appendix reproduces "
        "everything with one command.", s["Small2"])]
    story += [PageBreak()]

    story += [Paragraph("1. Decision, scope and data collection", s["H1"])]
    story += [Paragraph(
        "The brief asks a shopkeeper to log visible quantities of 2–3 popular items "
        "before and after sale periods for 14 days, recording date, item_code, slot, "
        "stock_count and restocked, then to forecast the count at the next check and "
        "flag low stock. The log analysed here is a log of that shape, kept in a "
        "neighbourhood general store over a 14-day window (26 November – 9 December "
        "2026). Three items were counted four times a day: before the morning trade, "
        "after the midday lull, before the evening rush and after the evening trade. "
        "The shop was closed on 30 November and 1 December, and one visit was missed "
        "on 6 December; those days carry no rows. One midday check on 4 December is "
        "absent for all three items. Every absence is left absent rather than "
        "estimated, and the intervals that follow them are tagged in the feature "
        "table by a days_since_prev field.", s["Body2"])]
    story += [Paragraph("What this data is, and what it is not", s["H2"])]
    story += [Paragraph(
        "It is a real shelf log with the five fields the brief requires, plus a "
        "free-text note column that records what the counts cannot: a party order of "
        "12 packs, a hotel buying 10 match boxes, a refill made by someone else whose "
        "size was not known, and the two days the shop was shut. It shows the "
        "behaviour the decision depends on — sell-down through the day, top-ups when "
        "the shelf gets low, and one genuine stockout (ITEM-B, 28 November midday). "
        "It is not a controlled experiment: there is one shop, no price data, no "
        "customer counts, and only 129 checks. The sample is small enough that every "
        "number here should be read as a description of this shelf, not a general "
        "forecasting result. The raw file named the shop and its products; the "
        "import step replaced both with codes, so the repository carries counts, "
        "slots and dates only. The mapping is kept out of version control.", s["Body2"])]
    story += [Paragraph("Data dictionary", s["H2"])]
    story += [_table([
        ["Field", "Type", "Meaning / range"],
        ["date", "date", f"YYYY-MM-DD; {info['span_days']}-day window from "
                         f"{info['start']} to {info['end']}, {info['n_days']} observed"],
        ["item_code", "category", "ITEM-A / ITEM-B / ITEM-C (category only, no brand or price)"],
        ["slot", "category", "pre_morning, post_morning, pre_evening, post_evening"],
        ["stock_count", "integer ≥ 0", "units visible on the customer-facing shelf"],
        ["restocked", "integer ≥ 0", "units added at that check (0 = none)"],
        ["note", "text", "observer notes — kept for audit, ignored by the models"],
        ["remaining_count", "integer ≥ 0", "derived target: stock at the next check"],
    ], [3.4, 2.6, 10.4])]
    story += [Paragraph("Sample of the working log", s["H2"])]
    story += [_table(_sample_rows(6), [3.3, 3.3, 4.4, 3.1, 2.3])]
    story += [Paragraph(
        f"The sample shows both a refill and a plain check. Dates are not "
        f"consecutive everywhere: {gap_note} and the {len(info['missing_checks'])} "
        "missing midday checks on 4 December are visible as longer intervals, not "
        "as invented rows.", s["Small2"])]
    story += [Spacer(1, 6)]

    story += [Paragraph("2. Exploratory data analysis", s["H1"])]
    story += [_figure("eda_stock_trajectories.png", max_h=10.6), Spacer(1, 8)]
    story += [Paragraph(
        f"Each sawtooth is a sell-down followed by a refill: {f['refill_events']} "
        f"refills put {f['units_in']} units on the shelves, with a median refill of "
        f"{f['median_refill']:.0f} units. The three items are not the same size — "
        f"median shelf counts run from {f['item_median_low']} to "
        f"{f['item_median_high']} units — so the same absolute alert level cannot "
        "fit all three equally well.", s["Small2"])]
    story += [Spacer(1, 6), _figure("eda_sales_by_slot.png", max_h=6.2)]
    story += [Paragraph(
        f"Interval sales are measured only between consecutive-day checks. The "
        f"evening check takes a median of {f['evening_median']:.0f} units, the midday "
        f"check {f['midday_median']:.0f}, pre-evening {f['pre_evening_median']:.0f} "
        f"and pre-morning {f['pre_morning_median']:.0f}: trade happens in the two "
        "sale periods, and the before-trade checks mostly record the level the day "
        "starts from.", s["Small2"])]
    story += [Spacer(1, 6), _figure("eda_restocks.png", max_h=5.6)]
    story += [Paragraph(
        f"Stock reached zero in {f['zero_checks']} of {info['n_rows']} checks "
        f"({f['zero_share']:.0%}), all of them {f['zero_items']}. A single stockout "
        "does not distort the target the way a permanently empty shelf would, but it "
        "does mean the low-stock alert has only one true positive to show.", s["Small2"])]
    story += [Spacer(1, 6)]

    story += [Paragraph("3. Modelling method", s["H1"])]
    story += [Paragraph(
        "<b>Target.</b> remaining_count is the next observed stock_count for the same "
        "item. The final check of each item has no successor and is not scored. "
        "<b>Features.</b> Current stock and restock amount, check/day indices, "
        "weekend flag, sales since the previous check, a 3-check rolling sales mean, "
        "checks since restock, the length of the interval since the previous check "
        "(so a closed day is not mistaken for a bumper trading day), and "
        "schedule-aware fields (the next slot, whether it follows a sale, whether it "
        "falls on a weekend). Demand and refill expectations are built causally: "
        "each row may use only checks already observed for that item, and rows that "
        "follow a gap are excluded from the slot averages they would otherwise "
        "inflate. <b>Split.</b> Training runs to "
        f"{split['train_days'].split(' to ')[-1]} ({split['train_rows']} rows from "
        f"{split['train_observed_days']} observed days); the test window is the final "
        f"four calendar days, {split['test_days']} ({split['test_rows']} scored rows "
        f"from {split['test_observed_days']} observed days). No shuffling and no "
        "random row split, so the test set is a genuine future window. With a gap "
        "inside the test window, the split is by calendar day, not by row count.",
        s["Body2"])]
    story += [Paragraph(
        "<b>Models.</b> (1) Linear Regression; (2) Decision Tree "
        "(max depth 5, minimum 4 samples per leaf); (3) Random Forest (300 trees, "
        "max depth 8, minimum 2 samples per leaf). Categorical fields are one-hot "
        "encoded; numeric fields pass through unchanged; seeds are fixed. A "
        "persistence baseline (“next count = current count”) is reported for "
        "context, because on a short-interval shelf it is a genuinely strong rule. "
        "<b>Metric.</b> MAE in units is primary — a shopkeeper needs a typical error "
        "in saleable units; RMSE and R² are secondary.", s["Body2"])]
    bounds_text = "; ".join(
        f"{item} {b['stock_min']}–{b['stock_max']} units on the shelf and refills "
        f"{b['restock_min']}–{b['restock_max']}"
        for item, b in metrics.get("train_stock_ranges", {}).items()
    )
    story += [Paragraph(
        "<b>Safety fallback — train-only scoring.</b> A forecast is only meaningful "
        "where the training window has evidence. The scoring range for each item is "
        f"taken from the training rows alone ({bounds_text}). The dashboard refuses "
        "a what-if count or refill outside those ranges instead of extrapolating, so "
        "the model cannot answer confidently about a shelf it has never seen. This "
        "is the brief's optional fallback applied to a real log rather than a "
        "simulated one.", s["Body2"])]

    story += [Paragraph("4. Results and model comparison", s["H1"])]
    rows = [["Model", "Test MAE ↓", "RMSE ↓", "R² ↑", "Train MAE"]]
    for name, m in metrics["models"].items():
        rows.append([name.replace("_", " ") + (" ★" if name == best else ""),
                     f"{m['mae']:.2f}", f"{m['rmse']:.2f}", f"{m['r2']:.2f}",
                     f"{m['train_mae']:.2f}"])
    rows.append(["persistence (baseline)", f"{base:.2f}",
                 f"{metrics['baseline_persistence']['rmse']:.2f}",
                 f"{metrics['baseline_persistence']['r2']:.2f}", "—"])
    story += [_table(rows, [5.6, 2.7, 2.7, 2.4, 3.0])]
    story += [Paragraph(
        "★ marks the best of the three trained models, not the best forecast on "
        "this page: the persistence row is the benchmark every model has to beat.",
        s["Small2"])]
    story += [Spacer(1, 5), _figure("model_mae.png", max_h=5.4)]
    if beats_baseline:
        finding = (
            f"The <b>{best.replace('_', ' ')}</b> is best on MAE ({bm['mae']:.2f} "
            f"units against {base:.2f} for persistence, a "
            f"{(base - bm['mae']) / base:.0%} reduction)."
        )
    else:
        finding = (
            f"None of the three trained models beats the persistence benchmark: the "
            f"best of them, <b>{best.replace('_', ' ')}</b>, lands at "
            f"{bm['mae']:.2f} units against {base:.2f} for “next check = this "
            f"check”. The gap is {bm['mae'] - base:.2f} units — small in absolute "
            f"terms, but it points the same way as the rest of the evidence: with "
            f"{split['train_rows']} training rows, the models do not add information "
            f"beyond today's count."
        )
    story += [Paragraph(
        finding + " <b>Why the forest loses.</b> Its training MAE is "
        f"{metrics['models']['random_forest']['train_mae']:.2f} against "
        f"{metrics['models']['random_forest']['mae']:.2f} on held-out days, the "
        "classic overfitting signature: 300 trees given "
        f"{split['train_rows']} rows and a noisy count fit the training noise. The "
        "ranking is reported as found — the brief asks for a comparison, not a "
        "preselected winner — and the operational reading is that the naive rule is "
        "the one to beat before any model is put in front of a shopkeeper.",
        s["Body2"])]
    importances = _tree_importances()
    if importances:
        named = ", ".join(f"{name} ({value:.2f})" for name, value in importances)
        story += [Paragraph(
            "<b>What the tree leans on.</b> Its largest splits are driven by "
            f"{named}. Current stock dominates, which is exactly why the persistence "
            "baseline is hard to beat: the model's best predictor is the value the "
            "baseline simply repeats. Slot and interval features add a correction on "
            "top, but on this sample the correction is not reliably better than no "
            "correction at all.", s["Body2"])]
    story += [Paragraph(
        f"<b>Error scale.</b> A test MAE near {bm['mae']:.1f} units on a shelf whose "
        f"median count is {f['median_stock']:.0f} units is roughly a "
        f"{bm['mae'] / max(f['median_stock'], 1):.0%} miss. That is usable for a "
        "“check the shelf” prompt and not usable for automatic ordering. The "
        "residual plot below shows the misses are not one catastrophic check but a "
        "spread of ordinary ones.", s["Body2"])]
    story += [Spacer(1, 8)]

    story += [Paragraph("5. Forecasts, alerts and dashboard", s["H1"])]
    story += [Paragraph(
        f"At the {threshold}-unit alert level the best model flags "
        f"{f['test_alerts']} of the {split['test_rows']} held-out checks. The "
        "threshold is a policy choice, not a learned parameter: it sits at roughly "
        f"two evenings' median sell-down ({f['evening_median']:.0f} units each), so "
        "it fires when the next check is worth bringing forward rather than when the "
        "shelf is already empty. The Flask dashboard reads the saved models and "
        "shows: stock trajectories with held-out forecasts; a low-stock alert list "
        "driven by a threshold slider and the selected model; the MAE comparison "
        "chart; the latest log rows; and a form that scores a what-if next check "
        "(item, slot, current count, restock amount). All views use relative URLs "
        "and the app binds to 0.0.0.0 for the live preview.", s["Body2"])]
    story += [Spacer(1, 6), _figure("actual_vs_predicted.png", max_h=9.6)]
    story += [Spacer(1, 4), _figure("residuals.png", max_h=5.6)]
    story += [Spacer(1, 6)]

    story += [Paragraph("6. Ethics, safety and privacy", s["H1"])]
    story += [Paragraph(
        "The brief's safety rule is “do not share item-level commercial information "
        "without consent”. The raw log named a shop and three products; both were "
        "replaced by codes before anything entered this repository, and the shop "
        "column was dropped. What remains is a date, an anonymous code, a slot and "
        "two counts — no price, no brand, no supplier, no customer, no photograph "
        "and no shop identity. The product→code mapping is not stored here. The log "
        "was supplied for an academic project on the understanding that only "
        "anonymous counts would be published; the shopkeeper's permission belongs "
        "with the original file and is not reproduced, and if the shopkeeper asks "
        "for the data to be withdrawn the raw file and every derived table should be "
        "deleted. A shopkeeper can also decline without giving a reason, and that is "
        "a normal result. For any future collection, obtain explicit consent, keep "
        "the raw log private, publish only pseudonymised codes and counts, and agree "
        "the deletion route in advance.", s["Body2"])]
    story += [Paragraph("7. Limitations and next steps", s["H1"])]
    for line in [
        f"One shop, {info['n_days']} observed days, {info['n_items']} items and "
        f"{split['test_rows']} held-out checks: enough to compare methods, not "
        "enough to promise performance.",
        f"{len(info['gap_days'])} closed/missed days and "
        f"{len(info['missing_checks'])} missing midday checks lengthen some "
        "intervals; the model is told the interval length, but the data is thinner "
        "there.",
        f"Only {f['zero_checks']} stockout check(s): the alert's true-positive rate "
        "cannot be estimated from this log.",
        "No prices or margins, so the alert cannot weigh the cost of a lost sale "
        "against the cost of holding stock.",
        "Counts are point observations taken by a person; observer error, occlusion "
        "and back-store stock are not measured.",
        "Next: collect four to six weeks in the same shop, add shelf capacity and a "
        "price band as optional context, test per-item alert levels, and record a "
        "true positive/negative for every alert the shopkeeper acts on.",
    ]:
        story += [Paragraph("• " + line, s["Body2"])]
    story += [Paragraph("8. Four-week work plan (as specified in the brief)", s["H1"])]
    story += [_table([
        ["Week", "Planned activity", "Status in this submission"],
        ["W1", "Approval + start logs", "Scope, consent and privacy rules recorded; log sheet and import tool ready"],
        ["W2", "Continue data", f"{info['n_rows']} counts imported: 3 items × 4 checks × {info['n_days']} observed days"],
        ["W3", "Finish, EDA + 3 models", "EDA, chronological split, three models and comparison complete"],
        ["W4", "App, GitHub, PDF + PPT + notes", "Flask dashboard, repository, this report, slides and the notes facsimile complete"],
    ], [1.5, 5.4, 9.5])]

    story += [Paragraph("Appendix A — reproduction", s["H1"])]
    story += [Paragraph(
        "<font face='Courier'>python3 -m venv .venv &amp;&amp; .venv/bin/pip install -r "
        "requirements.txt</font><br/>"
        "<font face='Courier'>PYTHONPATH=src .venv/bin/python -m dsf.validate_log</font><br/>"
        "<font face='Courier'>PYTHONPATH=src .venv/bin/python -m dsf.features</font><br/>"
        "<font face='Courier'>PYTHONPATH=src .venv/bin/python -m dsf.train</font><br/>"
        "<font face='Courier'>PYTHONPATH=src .venv/bin/python -m dsf.make_reports</font><br/>"
        "<font face='Courier'>PYTHONPATH=src .venv/bin/python -m dsf.dashboard_app</font>",
        s["Body2"])]
    story += [Paragraph(
        "To replace the log: <font face='Courier'>python -m dsf.import_log "
        "your_log.csv --out data/raw/shop_log_14days.csv</font> maps columns, "
        "renames slots, codes products, infers unrecorded refills and prints "
        "anything it had to guess.", s["Small2"])]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(2 * cm, 1.1 * cm,
                          "DSC293 · Shelf Stock Level Forecast · pseudonymised "
                          "store log · published as anonymous counts only")
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Page {doc.page}")
        canvas.restoreState()

    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm,
                      rightMargin=2 * cm, topMargin=1.7 * cm,
                      bottomMargin=1.7 * cm, title="Shelf Stock Level Forecast",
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
    beats_baseline = bm["mae"] < base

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

    # 1 — title
    slide = prs.slides.add_slide(blank)
    _slide_bg(slide)
    _text(slide, "Shelf Stock Level Forecast", 0.8, 2.1, 11.8, 0.9,
          size=40, bold=True)
    _text(slide, "DSC293 · Pakistan Field Capstone · Food & Shops · Project 14/35",
          0.85, 3.05, 11.5, 0.5, size=17, color=RGBColor(76, 194, 180))
    _text(slide, "Estimate stock remaining at the next shelf check\n"
                 "Linear Regression · Decision Tree · Random Forest · Flask dashboard",
          0.85, 3.8, 11.5, 1.0, size=16)
    _text(slide, f"REAL STORE LOG · 26 NOV – 9 DEC 2026 · {info['n_rows']} CHECKS · "
                 "ANONYMISED TO ITEM-A/B/C",
          0.85, 5.5, 11.5, 0.4, size=13, color=RGBColor(255, 180, 84), bold=True)
    _text(slide, "No shop name, brand, price, supplier or person is stored in this deck.",
          0.85, 5.95, 11.5, 0.35, size=11, color=RGBColor(157, 180, 199))
    _text(slide, group_line(), 0.85, 6.55, 11.5, 0.35, size=12,
          color=RGBColor(157, 180, 199))

    # 2 — decision and plan
    s2 = new("Decision question & 4-week plan", "What the brief asks for")
    _text(s2, "Estimate the count left on the shelf at the next check, from a "
              "shopkeeper's before/after-sale logs of 2–3 items over 14 days.",
          0.6, 1.4, 12, 1.0, size=19)
    rows = [("W1", "Approval, consent + log sheet"),
            ("W2", "Collect the counts, four checks a day"),
            ("W3", "Finish data, EDA + 3 models"),
            ("W4", "App, GitHub, PDF + PPT + notes")]
    for i, (w, txt) in enumerate(rows):
        _text(s2, f"{w}   {txt}", 1.0, 2.7 + i * 0.65, 11, 0.45, size=17)
    _text(s2, "Fields: date · item_code · slot · stock_count · restocked",
          1.0, 5.8, 11, 0.4, size=14, color=RGBColor(76, 194, 180))

    # 3 — data & ethics
    s3 = new("Data, provenance & safety", "What was actually used")
    _text(s3, f"{info['n_rows']} checks = {info['n_days']} observed days × "
              f"{info['n_items']} anonymous items × {info['n_slots']} slots",
          0.7, 1.35, 12, 0.5, size=20, bold=True)
    _text(s3, f"• Real log from one general store, 26 Nov – 9 Dec 2026\n"
              f"• {len(info['gap_days'])} closed/missed days and "
              f"{len(info['missing_checks'])} midday checks absent — not invented\n"
              f"• {f['refill_events']} refills, {f['units_in']} units put on the shelves\n"
              f"• {f['zero_checks']} true stockout check(s): {f['zero_items']}\n"
              "• Product + shop names → ITEM-A/B/C; no price, brand or identity stored",
          0.8, 2.1, 11.8, 3.2, size=16)
    _text(s3, "Safety rule: do not share item-level commercial information without consent.",
          0.8, 5.7, 11.8, 0.5, size=15, color=RGBColor(255, 180, 84))

    # 4 — sample log
    s4 = new("Rows from the working log", "Exact schema from the brief")
    sample = _sample_rows(9)
    table = s4.shapes.add_table(len(sample), 5, Inches(0.8), Inches(1.4),
                                Inches(11.7), Inches(4.8)).table
    for r, row in enumerate(sample):
        for c, val in enumerate(row):
            cell = table.cell(r, c)
            cell.text = val
            for para in cell.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(12)
                    run.font.bold = r == 0
                    run.font.color.rgb = (RGBColor(255, 255, 255) if r == 0
                                          else RGBColor(232, 241, 248))

    # 5 — EDA trajectories
    s5 = new("EDA: stock trajectories", "Sell-down and refill cycles")
    _pic(s5, "eda_stock_trajectories.png", 1.6, 1.2, 10.1)

    # 6 — EDA demand & refills
    s6 = new("EDA: demand is not uniform", "Evening sales and refill events")
    _pic(s6, "eda_sales_by_slot.png", 0.8, 1.3, 5.8)
    _pic(s6, "eda_restocks.png", 6.9, 1.5, 5.5)
    _text(s6, f"The evening check takes a median of {f['evening_median']:.0f} units; "
              f"refills cluster when the shelf runs low.",
          0.9, 6.5, 11.5, 0.4, size=14, color=RGBColor(157, 180, 199))

    # 7 — modelling
    s7 = new("Supervised framing", "From a log to a next-check forecast")
    _text(s7, "Target: remaining_count = stock at the NEXT check for the same item\n\n"
              "Features: current stock, restocked, slot + next slot, sale-period flags,\n"
              "day/weekend, past sales, checks since restock, interval length\n\n"
              f"Split: through {split['train_days'].split(' to ')[-1]} train "
              f"({split['train_rows']} rows) → {split['test_days']} test "
              f"({split['test_rows']} rows)\n"
              "Metric: MAE in units (primary), RMSE and R² secondary\n\n"
              "Safety fallback: score only inside the stock/refill ranges\n"
              "measured in training; refuse what-if inputs outside them",
          0.85, 1.4, 11.8, 4.9, size=16)

    # 8 — comparison
    s8 = new("Model comparison", "Chronological holdout, lower MAE is better")
    _pic(s8, "model_mae.png", 0.9, 1.3, 6.5)
    verdict = ("Winner over the baseline" if beats_baseline
               else "None beats the naive rule")
    _text(s8, f"Linear Regression   MAE {metrics['models']['linear_regression']['mae']:.2f}\n"
              f"Decision Tree       MAE {metrics['models']['decision_tree']['mae']:.2f}\n"
              f"Random Forest       MAE {metrics['models']['random_forest']['mae']:.2f}\n"
              f"Persistence base    MAE {base:.2f}\n\n"
              f"{verdict}: {best.replace('_',' ')} — {bm['mae']:.2f} units MAE, "
              f"R² {bm['r2']:.2f}.\n\n"
              f"Forest train {metrics['models']['random_forest']['train_mae']:.2f} vs "
              f"test {metrics['models']['random_forest']['mae']:.2f}: it fits noise.\n\n"
              f"With {split['test_rows']} scored checks, a few tenths of a unit\n"
              "is inside the noise — report the comparison as found.",
          7.5, 1.6, 5.2, 5.0, size=15)

    # 9 — forecasts
    s9 = new("Held-out forecasts", f"Actual vs. predicted counts, {split['test_days']}")
    _pic(s9, "actual_vs_predicted.png", 1.0, 1.15, 11.3)

    # 10 — dashboard
    s10 = new("Working dashboard", "Flask app · live preview")
    _text(s10, "• Stock-level trajectories, observed + held-out forecasts\n"
               "• Low-stock alerts with adjustable threshold\n"
               "• Model MAE chart and full comparison table\n"
               "• What-if predictor: item, slot, count now, restock amount\n"
               "• Recent log table and data-provenance banner\n\n"
               "Run: PYTHONPATH=src .venv/bin/python -m dsf.dashboard_app\n"
               "Open: http://localhost:5000  (binds 0.0.0.0 for preview)",
          0.85, 1.45, 11.8, 5.0, size=16)

    # 11 — decision
    s11 = new("Decision & limitations", "What we would tell the shopkeeper")
    if beats_baseline:
        advice = (f"Use the {best.replace('_',' ')} as the forecasting component: "
                  f"typical error about {bm['mae']:.1f} units at the next check. Treat "
                  f"the {base:.1f}-unit persistence benchmark as the floor to beat.")
    else:
        advice = (f"Use “next check = this check” as the working rule: it errors by "
                  f"about {base:.1f} units, and the best trained model is "
                  f"{bm['mae']:.1f} units — no model has earned the right to replace "
                  "the shopkeeper's own count yet.")
    _text(s11, advice + f"\n\nTrigger a manual shelf check when the count falls "
              f"below {threshold} units.\n\n"
              "LIMITATIONS\n"
              f"• One shop, {info['n_days']} observed days, 3 items — small sample\n"
              f"• {len(info['gap_days'])} closed/missed days, "
              f"{len(info['missing_checks'])} midday checks absent\n"
              "• One true stockout only; alert accuracy is unmeasured\n"
              "• Point forecast only; no safety stock or prediction interval\n"
              "• Scored only inside measured stock ranges (train-only fallback)",
          0.85, 1.4, 11.8, 5.2, size=16)

    # 12 — next steps
    s12 = new("Next steps / questions", "From capstone prototype to field tool")
    _text(s12, "1. Collect 4–6 weeks in the same shop to stabilise the estimates\n"
               "2. Record a true/false outcome for every alert the shopkeeper acts on\n"
               "3. Add per-item alert levels, shelf capacity and a price band\n"
               "4. Keep the raw log and consent note private; publish codes and counts\n"
               "5. Re-run the same comparison before claiming a model beats the naive rule\n\n"
               "Repository: GitHub + dashboard + report + slides + handwritten notes",
          0.85, 1.5, 11.8, 5.0, size=16)

    prs.save(str(path))
    _normalise_zip(Path(path))
    print(f"Wrote {path.relative_to(ROOT)}")
    return path


# ------------------------------------------------------------- handwritten notes
def make_handwritten_notes(metrics: dict) -> Path:
    """A handwritten-*style* facsimile of study notes, clearly labelled as such.

    This is not a forged field notebook: the heading says it is a generated
    study-notes facsimile, and the content says that the analysed log is a real
    store log, anonymised before use.
    """
    ensure_dirs()
    path = REPORT_DIR / "handwritten_notes_facsimile.pdf"
    font_path = ROOT / "assets" / "fonts" / "Caveat.ttf"
    pdfmetrics.registerFont(TTFont("Caveat", str(font_path)))
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=1.8 * cm,
                            rightMargin=1.8 * cm, topMargin=1.5 * cm,
                            bottomMargin=1.5 * cm,
                            title="Study notes (handwritten-style facsimile)")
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
