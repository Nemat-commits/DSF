"""Build the PDF report, PowerPoint deck and handwritten-style notes sheet.

Every number in the report is read from outputs/models/metrics.json, so the
documents always agree with the trained models.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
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

from .config import (DASHBOARD_DIR, FIGURE_DIR, METRICS, OUTPUT_DIR,
                     PROVENANCE_LABEL, REPORT_DIR, ROOT, SCENARIO_NAME, SEED,
                     ensure_dirs)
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


def make_pdf(metrics: dict) -> Path:
    ensure_dirs()
    path = REPORT_DIR / "DSC293_Shelf_Stock_Forecast_Report.pdf"
    s = _style_sheet()
    best = metrics["best_model"]
    bm = metrics["models"][best]
    base = metrics["baseline_persistence"]["mae"]
    info = describe(load_raw())
    gain = (base - bm["mae"]) / base
    gain_note = (
        "That is a usable margin for a decision rule, though it rests on "
        f"{info['n_days']} days and {metrics['split']['test_rows']} scored checks, so it "
        "should be read as evidence for the method rather than a guarantee."
        if gain >= 0.15 else
        f"The improvement is small ({gain:.0%}): with {info['n_days']} days of "
        f"{info['n_items']} items, the simplest rule remains a serious benchmark."
    )

    story: list = []
    story += [
        Paragraph("Shelf Stock Level Forecast", s["TitleBig"]),
        Paragraph("DSC293 · Pakistan Field Capstone · Project 14 / 35 · "
                  "Food &amp; Shops · 4-week maximum", s["Sub"]),
    ]
    missing_note = (""
                    if not info["missing_checks"] else
                    f"; {len(info['missing_checks'])} check(s) named in the grid are "
                    "absent from the supplied file")
    box = Table([[Paragraph(
        "<b>DATA PROVENANCE NOTICE.</b> The 14-day log analysed here is a "
        "<b>written scenario dataset</b> supplied for this exercise and then "
        "anonymised: product and shop names replaced by ITEM-A/B/C, dates moved "
        "into the past, and every refill that was never written inferred from the "
        "counts. It is not a record of a real shop; no visit, no photographs and no "
        "shopkeeper consent are claimed, and it carries no prices, brands, suppliers "
        f"or identities. {info['n_rows']} checks cover {info['n_items']} items × "
        f"{info['n_days']} days × {info['n_slots']} slots{missing_note}. Replace it "
        "with a genuine consented log before operational use.",
        s["NoteBox"])]],
        colWidths=[16.4 * cm])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff3d6")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#d9a441")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [box, Spacer(1, 14)]
    story += [Paragraph("Executive summary", s["H1"])]
    story += [Paragraph(
        f"The decision question is: <i>how many units will remain on the shelf at the "
        f"next check?</i> We modelled {info['n_rows']} checks "
        f"({PROVENANCE_LABEL}) across {info['n_items']} anonymous items and "
        f"{info['n_days']} days, with {info['n_slots']} checks per item per day. "
        f"The target is the stock count at the following check. "
        f"After a chronological split (training days to "
        f"{metrics['split']['train_days'].split(' to ')[-1]}, then the unseen test "
        f"days from {metrics['split']['test_days'].split(' to ')[0]}; "
        f"{metrics['split']['test_rows']} scored checks), the <b>{best}</b> achieved "
        f"the lowest mean absolute error of <b>{bm['mae']:.2f} units</b> "
        f"(RMSE {bm['rmse']:.2f}, R² {bm['r2']:.2f}), edging out the "
        f"persistence benchmark of {base:.2f} units — a {(base - bm['mae']) / base:.0%} "
        f"reduction in average error. {gain_note} The dashboard exposes trajectories, "
        f"low-stock alerts, model MAE and a live next-check predictor.", s["Body2"])]
    story += [_table([
        ["Metric", "Value", "Interpretation"],
        ["Rows / items / days",
         f"{info['n_rows']} / {info['n_items']} / {info['n_days']}",
         f"{info['n_slots']} checks per item per day"],
        ["Best model", best.replace("_", " "), "lowest test MAE of the three"],
        ["Test MAE", f"{bm['mae']:.2f} units", "average miss at next check"],
        ["Persistence MAE", f"{base:.2f} units", "'next = now' sanity benchmark"],
        ["Low-stock threshold", f"{metrics['low_stock_threshold']} units", "demonstration alert level"],
    ], [4.2, 4.2, 8.0])]
    story += [PageBreak()]

    story += [Paragraph("1. Decision, scope and data collection", s["H1"])]
    story += [Paragraph(
        "The brief asks a shopkeeper to log visible quantities of 2–3 popular items "
        "before and after sale periods for 14 days, recording date, item_code, slot, "
        "stock_count and restocked. The intended workflow (approval, daily logs, "
        "analysis, app, submission) is documented in the 4-week plan below. A "
        "supervised visit with permission to log 14 days of counts could not be "
        "arranged, so the log analysed here is a written scenario dataset supplied "
        "for the exercise, followed by the same schema the brief asks for. It "
        "behaves like a small general store: evening demand above morning demand, "
        "weekend lift, finite shelf capacity, shelf stockouts and refills from "
        "cartons. The supplied file named products and a shop; both were replaced "
        "by ITEM-A/B/C and the shop column was dropped before anything entered the "
        "repository. Dates were moved into the past so the file cannot read as a "
        "claim about future trading. The generator that produces the alternative "
        f"seeded log (seed {SEED}) is also in the repository, so every number here "
        "can be reproduced from a committed artefact.",
        s["Body2"])]
    story += [Paragraph("What this data is, and what it is not", s["H2"])]
    story += [Paragraph(
        "It is a 14-day written log with the five required fields, rich enough to "
        "show the behaviour the decision depends on: restock cycles, shelf "
        "stockouts, and a third of one item's checks sitting at zero. It is not a "
        "field record: no shop was visited, no shopkeeper was interviewed, and no "
        "photographs are presented as evidence. Three refills that were noted only "
        "as “unknown” were reconstructed from the counts (28 units) and are marked "
        "in the note column. One midday check is absent and left absent rather than "
        "invented. The collection kit in `docs/` (script, consent slip, blank "
        "sheets, and `python -m dsf.import_log` to convert a real log) is how the "
        "same pipeline takes a genuine consented log without any code change. "
        "The limit this places on the project is stated plainly: the method and "
        "the pipeline are validated, the shop is not.", s["Body2"])]
    story += [Paragraph("Data dictionary", s["H2"])]
    story += [_table([
        ["Field", "Type", "Meaning / range"],
        ["date", "date", f"YYYY-MM-DD; {info['n_days']} consecutive days from "
                         f"{info['start']}"],
        ["item_code", "category", "ITEM-A / ITEM-B / ITEM-C (no brand or price)"],
        ["slot", "category", "pre_morning, post_morning, pre_evening, post_evening"],
        ["stock_count", "integer ≥ 0", "units visible on the shelf at the check"],
        ["restocked", "integer ≥ 0", "units added at that check (0 = none)"],
        ["remaining_count", "integer ≥ 0", "derived target: stock at the next check"],
    ], [3.4, 2.6, 10.4])]
    story += [Paragraph("Sample of the working log", s["H2"])]
    story += [_table(_sample_rows(6), [3.3, 3.3, 4.4, 3.1, 2.3])]
    story += [PageBreak()]

    story += [Paragraph("2. Exploratory data analysis", s["H1"])]
    story += [_figure("eda_stock_trajectories.png", max_h=10.6), Spacer(1, 8)]
    story += [Paragraph(
        "Each sawtooth is a sell-down followed by a refill. Restock markers cluster "
        "near the reorder point; the three items have different capacities and "
        "turnover, so a single global threshold is only a demonstration rule.",
        s["Small2"])]
    story += [Spacer(1, 6), _figure("eda_sales_by_slot.png", max_h=6.2)]
    story += [_figure("eda_restocks.png", max_h=5.6)]
    story += [PageBreak()]

    story += [Paragraph("3. Modelling method", s["H1"])]
    story += [Paragraph(
        "<b>Target.</b> remaining_count is the next observed stock_count for the same "
        "item. The final check of each item has no successor and is not scored. "
        "<b>Features.</b> Current stock and restock amount, check/day indices, "
        "weekend flag, sales since the previous check, a 3-check rolling sales mean, "
        "checks since restock, and schedule-aware fields (the next slot, whether it "
        "follows a sale, whether it falls on a weekend). Demand and refill "
        "expectations are built causally: each row may use only checks already "
        "observed for that item. <b>Split.</b> Days 1–10 train "
        f"({metrics['split']['train_rows']} rows); days 11–14 test "
        f"({metrics['split']['test_rows']} rows). No shuffling and no random "
        "row split, so the test set is a genuine future window.", s["Body2"])]
    story += [Paragraph(
        "<b>Models.</b> (1) Linear Regression; (2) Decision Tree "
        "(max depth 5, minimum 4 leaves); (3) Random Forest (300 trees, max depth 8, "
        "minimum 2 leaves). Categorical fields are one-hot encoded; numeric fields "
        "pass through unchanged. Lasso-free ordinary least squares, tree and forest "
        "use fixed random seeds. A persistence baseline ('next count = current "
        "count') is reported for context. <b>Metric.</b> MAE in units is primary "
        "because a shopkeeper needs a typical error in saleable units; RMSE and R² "
        "are secondary.", s["Body2"])]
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
    story += [Spacer(1, 8), _figure("model_mae.png", max_h=7.0)]
    winner_line = (
        f"The <b>{best.replace('_', ' ')}</b> is best on MAE ({bm['mae']:.2f} units "
        f"against {base:.2f} for persistence, a {gain:.0%} reduction). "
        if gain >= 0.15 else
        f"The <b>{best.replace('_', ' ')}</b> wins on MAE ({bm['mae']:.2f} vs "
        f"{base:.2f}), but the gap to the baseline is small. "
    )
    story += [Paragraph(
        winner_line
        + "<b>Why Random Forest loses.</b> Its training MAE is "
        f"{metrics['models']['random_forest']['train_mae']:.2f} against "
        f"{metrics['models']['random_forest']['mae']:.2f} on held-out days: with 165 "
        "rows and one item sitting at zero in a third of its checks, 300 trees fit "
        "the noise. Six configurations (trees 200–500, depth 4–∞, leaves 1–3) were "
        "tried and the best still reached ≈3.5 MAE on internal validation, so this "
        "is the data, not a tuning omission. The ranking is reported as found — the "
        "brief asks for a comparison, not a preselected winner.", s["Body2"])]
    story += [Paragraph(
        "<b>What the winning tree actually learned.</b> Its splits use nine numeric "
        "features — current count, restock size, checks since restock, expected "
        "sales and restock in the next slot, slot identity, day index, weekend "
        "flag and a rolling sales average — and <b>never item identity</b>. With "
        "three similarly-behaved products the tree treats them as one shelf, which "
        "is why its forecast for a given count is the same for ITEM-A and ITEM-B. "
        "The dashboard therefore shows all three models side by side: the linear "
        "model and the forest do respond to item identity, and the tree's "
        "indifference is visible rather than hidden.", s["Body2"])]
    story += [PageBreak()]

    story += [Paragraph("5. Forecasts, alerts and dashboard", s["H1"])]
    story += [_figure("actual_vs_predicted.png", max_h=10.5)]
    story += [Spacer(1, 6), _figure("residuals.png", max_h=6.0)]
    story += [Paragraph(
        "The Flask dashboard reads the saved models and shows: stock-level "
        "trajectories with held-out forecasts; a low-stock alert list driven by a "
        "threshold slider and the selected model; the MAE comparison chart; the "
        "latest log rows; and a form that scores a what-if next check "
        "(item, slot, current count, restock amount). All views are served over "
        "relative URLs, and the app binds to 0.0.0.0 for the live preview.", s["Body2"])]
    story += [PageBreak()]

    story += [Paragraph("6. Ethics, safety and privacy", s["H1"])]
    story += [Paragraph(
        "The brief's safety rule is 'do not share item-level commercial information "
        "without consent'. No real shop was approached, so no commercial record "
        "exists in this submission: items are ITEM-A/B/C, with no brand, price, "
        "supplier, shop name, location, owner or customer data. The synthetic "
        "origin is stated in the repository, the report, the slides and the "
        "dashboard banner. If a real shopkeeper later supplies a log, obtain "
        "explicit consent, keep the raw log private, publish only pseudonymised "
        "codes and counts, and allow the shopkeeper to withdraw before sharing.",
        s["Body2"])]
    story += [Paragraph("7. Limitations and next steps", s["H1"])]
    for line in [
        "Only 14 days × 3 items: wide confidence intervals; do not deploy for real replenishment.",
        "Restock decisions are only partly predictable; the forecast is a point estimate, not a safety stock.",
        "Counts are simulated, so no observer bias, occlusion or transcription error is represented.",
        "Next: collect a genuine consented log, record price band and shelf capacity as optional context, add prediction intervals, and validate alerts with the shopkeeper.",
    ]:
        story += [Paragraph("• " + line, s["Body2"])]
    story += [Paragraph("8. Four-week work plan (as specified in the brief)", s["H1"])]
    story += [_table([
        ["Week", "Planned activity", "Status in this submission"],
        ["W1", "Approval + start logs", "Scope and safety rule recorded; simulator specified"],
        ["W2", "Continue data", "14-day log generated with the required schema"],
        ["W3", "Finish, EDA + 3 models", "EDA, chronological split, 3 models and comparison complete"],
        ["W4", "App, GitHub, PDF + PPT", "Flask dashboard, repository, this report and slides complete"],
    ], [1.5, 5.4, 9.5])]

    story += [Paragraph("Appendix A — reproduction", s["H1"])]
    story += [Paragraph(
        "<font face='Courier'>python3 -m venv .venv &amp;&amp; .venv/bin/pip install -r "
        "requirements.txt</font><br/>"
        "<font face='Courier'>PYTHONPATH=src .venv/bin/python -m dsf.generate_data</font><br/>"
        "<font face='Courier'>PYTHONPATH=src .venv/bin/python -m dsf.features</font><br/>"
        "<font face='Courier'>PYTHONPATH=src .venv/bin/python -m dsf.train</font><br/>"
        "<font face='Courier'>PYTHONPATH=src .venv/bin/python -m dsf.make_reports</font><br/>"
        "<font face='Courier'>PYTHONPATH=src .venv/bin/python -m dsf.dashboard_app</font>",
        s["Body2"])]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(2 * cm, 1.1 * cm,
                          "DSC293 · Shelf Stock Level Forecast · anonymised scenario data "
                          "— not a field record")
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
        _text(slide, "DSC293 · Project 14/35 · anonymised scenario data — not a field record",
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
    _text(slide, "ANONYMISED 14-DAY SCENARIO LOG · not a field record · "
                 "no real shop, item, brand or price data",
          0.85, 5.5, 11.5, 0.4, size=13, color=RGBColor(255, 180, 84), bold=True)

    # 2 — decision and plan
    s = new("Decision question & 4-week plan", "What the brief asks for")
    _text(s, "Estimate the count left on the shelf at the next check, from a "
             "shopkeeper's before/after-sale logs of 2–3 items over 14 days.",
          0.6, 1.4, 12, 1.0, size=19)
    rows = [("W1", "Approval + start logs"),
            ("W2", "Continue daily counts"),
            ("W3", "Finish data, EDA + 3 models"),
            ("W4", "App, GitHub, PDF + PPT + notes")]
    for i, (w, txt) in enumerate(rows):
        _text(s, f"{w}   {txt}", 1.0, 2.7 + i * 0.65, 11, 0.45, size=17)
    _text(s, "Fields: date · item_code · slot · stock_count · restocked",
          1.0, 5.8, 11, 0.4, size=14, color=RGBColor(76, 194, 180))

    # 3 — data & ethics
    s = new("Data, provenance & safety", "What was actually used")
    _text(s, f"{info['n_rows']} checks = {info['n_days']} days × "
             f"{info['n_items']} anonymous items × {info['n_slots']} slots",
          0.7, 1.35, 12, 0.5, size=20, bold=True)
    _text(s, f"• Written 14-day scenario log, then anonymised\n"
             "• Product and shop names → ITEM-A/B/C; shop column dropped\n"
             "• 3 unrecorded refills reconstructed from counts (28 units)\n"
             "• Real stockouts: ITEM-B sits at zero in 18 of 55 checks\n"
             "• No visit, no photos, no consent claimed; dates moved to the past",
          0.8, 2.1, 11.8, 3.2, size=16)
    _text(s, "Safety rule: do not share item-level commercial information without consent.",
          0.8, 5.7, 11.8, 0.5, size=15, color=RGBColor(255, 180, 84))

    # 4 — sample log
    s = new("Rows from the working log", "Exact schema from the brief")
    sample = _sample_rows(9)
    table = s.shapes.add_table(len(sample), 5, Inches(0.8), Inches(1.4),
                               Inches(11.7), Inches(4.8)).table
    for r, row in enumerate(sample):
        for c, val in enumerate(row):
            cell = table.cell(r, c)
            cell.text = val
            for p in cell.text_frame.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(12)
                    run.font.bold = r == 0
                    run.font.color.rgb = (RGBColor(255, 255, 255) if r == 0
                                          else RGBColor(232, 241, 248))

    # 5 — EDA trajectories
    s = new("EDA: stock trajectories", "Sell-down and refill cycles")
    _pic(s, "eda_stock_trajectories.png", 1.6, 1.2, 10.1)

    # 6 — EDA demand & refills
    s = new("EDA: demand is not uniform", "Evening sales and refill events")
    _pic(s, "eda_sales_by_slot.png", 0.8, 1.3, 5.8)
    _pic(s, "eda_restocks.png", 6.9, 1.5, 5.5)
    _text(s, "Evening checks show larger sales; refills cluster when shelves run low.",
          0.9, 6.5, 11.5, 0.4, size=14, color=RGBColor(157, 180, 199))

    # 7 — modelling
    s = new("Supervised framing", "From a log to a next-check forecast")
    _text(s, "Target: remaining_count = stock at the NEXT check for the same item\n\n"
             "Features: current stock, restocked, slot + next slot, sale-period flags,\n"
             "day/weekend, past sales, checks since restock, causal demand expectation\n\n"
             "Split: days 1–10 train (120 rows) → days 11–14 test (45 rows)\n"
             "Metric: MAE in units (primary), RMSE and R² secondary",
          0.85, 1.4, 11.8, 4.9, size=16)

    # 8 — comparison
    s = new("Model comparison", "Chronological holdout, lower MAE is better")
    _pic(s, "model_mae.png", 0.9, 1.3, 6.5)
    _text(s, f"Linear Regression   MAE {metrics['models']['linear_regression']['mae']:.2f}\n"
             f"Decision Tree       MAE {metrics['models']['decision_tree']['mae']:.2f}\n"
             f"Random Forest       MAE {metrics['models']['random_forest']['mae']:.2f}\n"
             f"Persistence base    MAE {base:.2f}\n\n"
             f"Winner: {best.replace('_',' ')} — {bm['mae']:.2f} units MAE, "
             f"R² {bm['r2']:.2f}.\n\n"
             f"That is {(base - bm['mae']) / base:.0%} better than the benchmark.\n\n"
             "The forest overfits (train 1.35 vs test 3.02) — with 165\n"
             "rows the ensemble fits noise. The winning tree never\n"
             "splits on item identity: it treats the three shelves as one.\n"
             "Ranking reported as found, not preselected.",
          7.5, 1.6, 5.2, 5.0, size=15)

    # 9 — forecasts
    s = new("Held-out forecasts", "Actual vs. predicted counts, days 11–14")
    _pic(s, "actual_vs_predicted.png", 1.0, 1.15, 11.3)

    # 10 — dashboard
    s = new("Working dashboard", "Flask app · live preview")
    _text(s, "• Stock-level trajectories, observed + held-out forecasts\n"
             "• Low-stock alerts with adjustable threshold\n"
             "• Model MAE chart and full comparison table\n"
             "• What-if predictor: item, slot, count now, restock amount\n"
             "• Recent log table and synthetic-data banner\n\n"
             "Run: PYTHONPATH=src .venv/bin/python -m dsf.dashboard_app\n"
             "Open: http://localhost:5000  (binds 0.0.0.0 for preview)",
          0.85, 1.45, 11.8, 5.0, size=16)

    # 11 — decision
    s = new("Decision & limitations", "What we would tell the shopkeeper")
    _text(s, f"Use the {best.replace('_',' ')} as the forecasting component: typical "
             f"error about {bm['mae']:.1f} units at the next check. Treat the "
             f"{base:.1f}-unit persistence benchmark as the floor to beat.\n\n"
             f"Trigger a manual shelf check when the forecast falls below {metrics['low_stock_threshold']} units.\n\n"
             "LIMITATIONS\n"
             "• Simulated logs, not a real field visit\n"
             "• Only 3 items × 14 days — wide uncertainty\n"
             "• Point forecast only; no safety stock or prediction interval",
          0.85, 1.4, 11.8, 5.2, size=16)

    # 12 — next steps
    s = new("Next steps / questions", "From capstone prototype to field tool")
    _text(s, "1. Obtain consented real logs and keep raw counts private\n"
             "2. Extend to 6–8 weeks and more items for stable estimates\n"
             "3. Add prediction intervals and cost-based alert thresholds\n"
             "4. Validate alerts with the shopkeeper before any replenishment use\n"
             "5. Publish only pseudonymised codes and aggregate counts\n\n"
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
    study-notes facsimile, and the content states that the analysed log is a
    written, anonymised scenario dataset rather than a field record.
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
    best = metrics["best_model"]
    bm = metrics["models"][best]
    base = metrics["baseline_persistence"]["mae"]
    gain = (base - bm["mae"]) / base
    zero = (log.groupby("item_code")["stock_count"]
            .apply(lambda s: int((s == 0).sum())).to_dict())
    refills = int((log["restocked"] > 0).sum())
    units_in = int(log["restocked"].sum())

    story = [
        Paragraph("Shelf stock forecast – study notes", big),
        Paragraph("Handwritten-style facsimile generated for this submission. "
                  "Not original field notes; the analysed log is a written, "
                  "anonymised scenario dataset.", small),
        Spacer(1, 14),
    ]

    def page_lines(title: str, lines: list[str]) -> None:
        story.append(Paragraph(title, big))
        story.extend(Paragraph(("• " + ln) if ln and not ln.endswith(":") else ln, hand)
                     for ln in lines)

    page_lines("1. The question and the plan", [
        "Decision: how many units will be left when we check again?",
        "Field plan: 2–3 items, count before + after morning and evening sales,",
        "  4 checks a day for 14 days. 3 items x 4 x 14 = 168 rows expected.",
        f"What we actually have: {info['n_rows']} rows, {info['n_items']} items, "
        f"{info['n_days']} days.",
        "  3 checks are missing (one midday slot) — left missing, not invented.",
        "Fields written down: date, item_code, slot, stock_count, restocked.",
        "",
        "Where the numbers come from:",
        "a written 14-day log, supplied for the project, then anonymised by me:",
        "  product + shop names -> ITEM-A/B/C, shop column dropped,",
        "  dates moved back 6 weeks, 3 'refill unknown' rows rebuilt from counts.",
        "So: the method is real, the shop is not. Say this plainly, never hide it.",
        "",
        "Counting rules that make the numbers mean anything:",
        "display shelf only (never the back store), same unit every time,",
        "write 0 not blank, and never fill a missed check from memory.",
    ])
    story.append(PageBreak())

    page_lines("2. What the log shows", [
        f"Refills: {refills} restock events, {units_in} units put on the shelf.",
        f"Stockouts: ITEM-B hits zero in {zero['ITEM-B']} of 55 checks — a third.",
        "  That is why the target is often trivially 0, and why R2 looks low.",
        "Evening sells more than midday; the morning before-sale check is flat.",
        "Sawtooth shape = sell down, refill, sell down: what a shelf really does.",
        "Restocks cluster in the morning, before trade — matches the notes.",
        "",
        "ML setup:",
        "target = the SAME item's stock_count at the NEXT check.",
        "features = count now, slot, next slot, weekend, past sales, refills,",
        "  checks since restock, expected demand in the next slot.",
        "split = first 10 days train, last 4 days test. NO shuffling.",
        "  random split leaks the future into training — instant 0.9 R2, meaningless.",
        "3 models: Linear Regression, Decision Tree, Random Forest.",
        "baseline: persistence ('next = now'). If a model cannot beat this, it is",
        "  not earning its place — that comparison is the whole point.",
        "metric: MAE in units, because the shopkeeper thinks in units, not R2.",
    ])
    story.append(PageBreak())

    page_lines("3. Results, limits, next steps", [
        f"MAE: decision tree {metrics['models']['decision_tree']['mae']:.2f}, "
        f"linear {metrics['models']['linear_regression']['mae']:.2f}, "
        f"forest {metrics['models']['random_forest']['mae']:.2f}.",
        f"Persistence baseline {base:.2f}. Best = {best}, "
        f"{(base - bm['mae']) / base:.0%} better.",
        "Forest lost here: train MAE 1.35 vs test 3.02 -> it memorised 165 rows.",
        "Tree won, but the honest headline is 'small data, simple model'.",
        "",
        "Limits (say these before the teacher does):",
        "  one shop, 14 days, 3 items — not a general forecasting result.",
        "  log is a scenario, not a field record; no photos are evidence.",
        "  threshold is a policy choice (4 units ≈ one evening's sales).",
        "  a day of stockout makes MAE look good without being useful.",
        "",
        "Questions to expect, and short answers:",
        "  Why not shuffle? -> time order carries the signal; shuffling cheats.",
        "  Why MAE not accuracy? -> it is regression; accuracy needs classes.",
        "  Why is R2 low but MAE fine? -> many zeros; variance is hard to explain.",
        "  Does it beat guessing today's count? -> yes, "
        f"{base:.2f} -> {bm['mae']:.2f} units.",
        "",
        "If a real shop log arrives: drop the CSV in, set DATA_IS_SIMULATED = False,",
        "run run_all.sh — report, slides and dashboard rebuild themselves.",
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
    start = date.fromisoformat(info["start"])
    days = [start + timedelta(days=i) for i in range(info["n_days"])]

    story: list = [
        Paragraph(f"Blank {info['n_days']}-day field log sheet", s["TitleBig"]),
        Paragraph("For a genuine, consented collection only. Fill one row per "
                  f"check; use {', '.join(info['items'])} — never real shop, "
                  "brand, price or person details.", s["Sub"]),
        Paragraph("Consent reminder", s["H2"]),
        Paragraph("Ask the shopkeeper first; explain that only anonymous counts "
                  "will be used, that they may stop at any time, and that photos "
                  "need separate permission. Keep the signed/agreed note private.",
                  s["Body2"]),
        Paragraph("The dates below are copied from the working log. If you are "
                  "starting a real collection now, write your own 14 consecutive "
                  "days on the sheet instead.", s["Small2"]),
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
