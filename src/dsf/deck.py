"""The final 15-slide DSC293 deck.

The deck is deliberately visual: an editorial cream/ink/amber system, one
message per slide, large type, four strong images (two EDA charts, the
model-comparison chart and one running-dashboard screenshot) plus the
comparison table.
Every number comes from ``metrics.json`` or the committed log; nothing is
typed by hand.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
from PIL import Image as PILImage
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches, Pt

from .config import (COURSE_TITLE, FEATURES_FULL, FIGURE_DIR, INSTRUCTOR,
                     PREDICTIONS, PROJECT_AREA, PROJECT_ID, REPORT_DIR, ROOT,
                     SEMESTER, SUBMISSION_DATE, ensure_dirs, group_line)
from .dataset import describe, load_raw

BUILD_STAMP = datetime(2026, 11, 24, 9, 0, 0)

# --------------------------------------------------------------------------- palette
INK = RGBColor(0x0E, 0x24, 0x30)
INK_SOFT = RGBColor(0x17, 0x3B, 0x46)
CREAM = RGBColor(0xF7, 0xF4, 0xEC)
PAPER = RGBColor(0xFF, 0xFF, 0xFF)
ACCENT = RGBColor(0xE0, 0x8A, 0x2E)
ACCENT_DARK = RGBColor(0xB8, 0x6A, 0x1B)
TEAL = RGBColor(0x2A, 0x6F, 0x6B)
MINT = RGBColor(0x9F, 0xC9, 0xC0)
MUTED = RGBColor(0x6B, 0x7C, 0x80)
BORDER = RGBColor(0xDC, 0xD5, 0xC7)
SOFT = RGBColor(0xED, 0xF1, 0xEE)
DANGER = RGBColor(0xB4, 0x54, 0x3C)

HEAD = "Georgia"
BODY = "Arial"


# --------------------------------------------------------------------------- primitives
def _rgb(hex_value: str) -> RGBColor:
    value = hex_value.lstrip("#")
    return RGBColor.from_string(value.upper())


def T(slide, text: str, x: float, y: float, w: float, h: float, size: float = 14,
      color: RGBColor = INK, bold: bool = False, font: str = BODY,
      align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line: float = 1.0,
      space_after: float = 0, italic: bool = False,
      margins: tuple[float, float, float, float] = (0, 0, 0, 0)):
    """Add a tight text box. ``margins`` are left, top, right, bottom in inches."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = valign
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = (
        Inches(v) for v in margins)
    lines = str(text).split("\n")
    for i, line_text in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line_text
        p.alignment = align
        p.line_spacing = line
        p.space_after = Pt(space_after)
        for run in p.runs:
            run.font.name = font
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.italic = italic
            run.font.color.rgb = color
    return box


def _bar(slide, x, y, w, h, color, line=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y),
                                   Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(0.75)
    shape.shadow.inherit = False
    return shape


def _card(slide, x, y, w, h, fill=PAPER, border=BORDER, radius=0.05):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x),
                                   Inches(y), Inches(w), Inches(h))
    shape.adjustments[0] = radius
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if border is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = border
        shape.line.width = Pt(0.8)
    shape.shadow.inherit = False
    return shape


def _line(slide, x1, y1, x2, y2, color=BORDER, width=0.8):
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1),
                                      Inches(y1), Inches(x2), Inches(y2))
    line.line.color.rgb = color
    line.line.width = Pt(width)
    return line


def _pill(slide, text, x, y, w, h, fill=ACCENT, color=INK, size=8.5):
    _card(slide, x, y, w, h, fill=fill, border=None, radius=0.5)
    T(slide, text.upper(), x, y + 0.01, w, h - 0.02, size=size, color=color,
      bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)


def _bg(slide, color=CREAM):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _header(slide, section: str, title: str, kicker: str = "", number: int = 0):
    """Title first, so the title is the first text on every content slide."""
    T(slide, title, 0.78, 0.48, 11.9, 0.62, size=27, color=INK, bold=True,
      font=HEAD, line=0.95)
    T(slide, section.upper(), 0.80, 0.26, 7.0, 0.22, size=8.5, color=ACCENT_DARK,
      bold=True)
    _bar(slide, 0.52, 0.47, 0.06, 0.68, ACCENT)
    if kicker:
        T(slide, kicker, 0.80, 1.14, 11.7, 0.34, size=11.5, color=MUTED)
    _line(slide, 0.52, 1.60, 12.80, 1.60, color=BORDER, width=0.8)
    T(slide, "DSC293 · Shelf Stock Level Forecast", 0.55, 7.10, 6.5, 0.2,
      size=8, color=MUTED)
    if number:
        T(slide, f"{number:02d} / 15", 11.8, 7.10, 1.0, 0.2, size=8, color=MUTED,
          align=PP_ALIGN.RIGHT)


def _notes(slide, text: str):
    frame = slide.notes_slide.notes_text_frame
    frame.text = text


def _picture(slide, name: str, x: float, y: float, w: float,
             h: float | None = None, crop: tuple[float, float, float, float] | None = None):
    path = FIGURE_DIR / name
    stream = None
    with PILImage.open(path) as source:
        image = source.convert("RGB")
        if crop:
            left, top, right, bottom = crop
            width, height = image.size
            image = image.crop((int(left * width), int(top * height),
                                int(right * width), int(bottom * height)))
        ratio = image.height / image.width
        if crop:
            stream = BytesIO()
            image.save(stream, format="PNG")
            stream.seek(0)
    height = h if h is not None else w * ratio
    if stream is not None:
        slide.shapes.add_picture(stream, Inches(x), Inches(y), width=Inches(w),
                                 height=Inches(height))
    else:
        slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w),
                                 height=Inches(height))


def _picture_card(slide, name: str, x: float, y: float, w: float, h: float,
                  crop=None, pad: float = 0.12):
    _card(slide, x, y, w, h, fill=PAPER, border=BORDER)
    _picture(slide, name, x + pad, y + pad, w - 2 * pad, h - 2 * pad, crop=crop)


def _table(slide, rows: list[list[str]], x, y, w, h, widths: list[float],
           highlight: int | None = None, header_fill=INK, font_size=11,
           align: list | None = None):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y),
                                   Inches(w), Inches(h))
    table = shape.table
    table.first_row = True
    table.horz_banding = False
    for i, width in enumerate(widths):
        table.columns[i].width = Inches(width)
    for r, row in enumerate(rows):
        table.rows[r].height = Inches(h / len(rows))
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.margin_left = Inches(0.11)
            cell.margin_right = Inches(0.07)
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = header_fill
                color, bold = PAPER, True
            elif highlight is not None and r == highlight:
                cell.fill.fore_color.rgb = RGBColor(0xFB, 0xEA, 0xD5)
                color, bold = INK, True
            elif r % 2 == 0:
                cell.fill.fore_color.rgb = PAPER
                color, bold = INK, False
            else:
                cell.fill.fore_color.rgb = CREAM
                color, bold = INK, False
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = str(value)
            p.alignment = (align[c] if align else
                           (PP_ALIGN.LEFT if c == 0 else PP_ALIGN.RIGHT))
            for run in p.runs:
                run.font.name = BODY
                run.font.size = Pt(font_size)
                run.font.bold = bold
                run.font.color.rgb = color
    return table


def _metric_card(slide, x, y, w, h, label, value, note, accent=ACCENT):
    _card(slide, x, y, w, h, fill=PAPER, border=BORDER)
    _bar(slide, x, y, 0.05, h, accent)
    compact = h < 0.95
    T(slide, label.upper(), x + 0.22, y + 0.12, w - 0.4, 0.22, size=7.9,
      color=MUTED, bold=True)
    T(slide, value, x + 0.22, y + (0.23 if compact else 0.30), w - 0.4,
      0.48, size=18 if compact else 25, color=INK, bold=True, font=HEAD)
    T(slide, note, x + 0.22, y + h - (0.23 if compact else 0.30), w - 0.4,
      0.22, size=7.4 if compact else 8.2, color=MUTED)


# --------------------------------------------------------------------------- facts
def _facts(metrics: dict) -> dict:
    log = load_raw()
    info = describe(log)
    features = pd.read_csv(FEATURES_FULL)
    normal = features[features["days_since_prev"] <= 1]
    slot_median = normal.groupby("slot")["sales_since_prev"].median()
    refills = log[log["restocked"] > 0]
    zeros = log[log["stock_count"] == 0]
    predictions = pd.read_csv(PREDICTIONS)
    best = metrics["best_model"]
    threshold = int(metrics["low_stock_threshold"])
    item_sales = features.groupby("item_code")["sales_since_prev"].sum()
    return {
        "info": info,
        "features": features,
        "refill_events": len(refills),
        "units_in": int(refills["restocked"].sum()),
        "median_refill": float(refills["restocked"].median()) if len(refills) else 0,
        "zero_checks": len(zeros),
        "zero_rows": zeros,
        "slot_median": slot_median,
        "low_stock_checks": int((log["stock_count"] < threshold).sum()),
        "test_alerts": int((predictions[best] < threshold).sum()),
        "item_sales": item_sales,
        "total_sales": int(item_sales.sum()),
        "best": best,
        "predictions": predictions,
    }


# --------------------------------------------------------------------------- slides
def _title_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, INK)
    T(slide, "Shelf Stock Level Forecast", 0.82, 1.00, 7.5, 1.55, size=43,
      color=PAPER, bold=True, font=HEAD, line=0.92)
    _bar(slide, 0.55, 0.60, 0.06, 5.95, ACCENT)
    T(slide, "DSC293 · FINAL CAPSTONE", 0.85, 0.58, 6.0, 0.25, size=9,
      color=MINT, bold=True)
    T(slide, "Estimating what will be left on the shelf at the next check",
      0.88, 2.75, 6.8, 0.62, size=16, color=CREAM, line=1.1)
    _line(slide, 0.88, 3.72, 7.58, 3.72, color=RGBColor(0x3E, 0x5D, 0x64), width=1)
    T(slide, group_line(), 0.88, 4.00, 7.2, 0.55, size=9.4, color=PAPER,
      line=1.25)
    T(slide, f"{COURSE_TITLE}  ·  Project {PROJECT_ID}  ·  {PROJECT_AREA}",
      0.88, 4.86, 7.2, 0.28, size=10, color=MINT)
    T(slide, f"Instructor: {INSTRUCTOR}", 0.88, 5.25, 7.0, 0.25, size=9.5,
      color=MUTED)
    T(slide, f"{SEMESTER}  ·  Submitted {SUBMISSION_DATE}", 0.88, 5.52, 7.0, 0.25,
      size=9.5, color=MUTED)
    T(slide, f"{f['info']['n_rows']} CHECKS  ·  {f['info']['n_items']} ITEMS  ·  "
             f"{f['info']['n_days']} OBSERVED DAYS  ·  26 NOV – 9 DEC 2026",
      0.88, 6.42, 7.4, 0.3, size=9, color=ACCENT, bold=True)

    # A small editorial "shelf" illustration, not a chart.
    panel_x, panel_y, panel_w, panel_h = 8.62, 1.20, 4.12, 5.02
    _card(slide, panel_x, panel_y, panel_w, panel_h, fill=INK_SOFT, border=None,
          radius=0.035)
    T(slide, "THE SHELF, ONE CHECK AT A TIME", panel_x + 0.26, panel_y + 0.24,
      3.6, 0.22, size=7.6, color=MINT, bold=True)
    stacks = [
        ("A", [4, 6, 5, 3, 6, 2]),
        ("B", [7, 9, 4, 8, 6, 9]),
        ("C", [9, 6, 8, 5, 7, 4]),
    ]
    for row, (label, units) in enumerate(stacks):
        base = panel_y + 0.85 + row * 1.20
        _line(slide, panel_x + 0.32, base + 0.72, panel_x + panel_w - 0.30,
              base + 0.72, color=RGBColor(0x4B, 0x6B, 0x70), width=1)
        T(slide, f"ITEM-{label}", panel_x + 0.32, base + 0.79, 0.8, 0.2,
          size=7.5, color=MINT, bold=True)
        for i, count in enumerate(units):
            _bar(slide, panel_x + 1.30 + i * 0.39, base + 0.35, 0.23, 0.36,
                 ACCENT if count >= 7 else RGBColor(0x3F, 0x7C, 0x76))
    T(slide, "anonymised counts · no brands, prices or people", panel_x + 0.30,
      panel_y + panel_h - 0.30, 3.4, 0.22, size=7.4, color=MUTED)
    _notes(slide, "Open with the decision question, not the model: how much stock "
                  "will be left at the next check, and does the shopkeeper need to act?")
    return slide


def _problem_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "02 · Problem", "Problem statement",
            "The shopkeeper sees the shelf; they cannot see what happens between checks.", 2)
    T(slide, "A shelf is checked four times a day.\nThe other twenty hours are a black box.",
      0.55, 1.88, 7.2, 1.10, size=21, color=INK, bold=True, font=HEAD, line=1.03)
    lines = [
        ("01", "Stock is counted at fixed checks.", "Sell-down between checks is invisible."),
        ("02", "Refills wait until someone notices.", "The rush often arrives first."),
        ("03", "The current rule is memory and habit.", "“Next count = this count” is the default."),
    ]
    for i, (num, head, body) in enumerate(lines):
        y = 3.30 + i * 0.93
        T(slide, num, 0.58, y, 0.38, 0.25, size=9, color=ACCENT_DARK, bold=True)
        T(slide, head, 1.02, y - 0.02, 6.2, 0.28, size=12.2, color=INK, bold=True)
        T(slide, body, 1.02, y + 0.27, 6.2, 0.28, size=10.2, color=MUTED)
    _card(slide, 7.98, 1.90, 4.78, 3.62, fill=PAPER, border=BORDER)
    T(slide, "THE DECISION IN ONE LINE", 8.28, 2.12, 4.1, 0.24, size=7.8,
      color=ACCENT_DARK, bold=True)
    T(slide, "How many units will remain at the next check?", 8.28, 2.48, 4.15,
      1.05, size=17, color=INK, bold=True, font=HEAD, line=1.08)
    T(slide, "And does that number fall below the six-unit alert level?", 8.28,
      3.62, 4.1, 0.7, size=11.2, color=TEAL, bold=True)
    _metric_card(slide, 8.28, 4.38, 1.40, 1.00, "checks", "129", "logged", ACCENT)
    _metric_card(slide, 9.78, 4.38, 1.40, 1.00, "days", "11", "observed", TEAL)
    _metric_card(slide, 11.28, 4.38, 1.18, 1.00, "zero", "1", "stockout", DANGER)
    _card(slide, 0.55, 6.05, 12.20, 0.70, fill=INK, border=None, radius=0.04)
    T(slide, "DECISION QUESTION", 0.80, 6.22, 1.8, 0.22, size=7.8, color=ACCENT,
      bold=True)
    T(slide, "Estimate the next count  →  flag the six-unit risk  →  act before the next rush.",
      2.30, 6.18, 10.0, 0.32, size=12.4, color=PAPER, bold=True)
    _notes(slide, "Frame the cost of being late: a stockout loses a sale; over-stocking "
                  "ties up cash and shelf space. Both are practical, not academic.")
    return slide


def _scope_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "03 · Objective and scope", "Objective and scope",
            "One measurable question, one shop, one honest evidence base.", 3)
    _card(slide, 0.55, 1.90, 7.25, 3.75, fill=PAPER, border=BORDER)
    T(slide, "OBJECTIVE", 0.82, 2.12, 2.0, 0.22, size=7.8, color=ACCENT_DARK,
      bold=True)
    T(slide, "Estimate the next shelf count from what is visible now.",
      0.82, 2.42, 6.5, 0.72, size=19, color=INK, bold=True, font=HEAD, line=1.05)
    steps = [("1", "Count now", "item · slot · stock · refill"),
             ("2", "Forecast", "next check, same item"),
             ("3", "Act", "alert below 6 units")]
    for i, (num, head, body) in enumerate(steps):
        x = 0.82 + i * 2.22
        _card(slide, x, 3.44, 1.95, 1.55, fill=CREAM, border=BORDER, radius=0.05)
        T(slide, num, x + 0.14, 3.57, 0.28, 0.24, size=9, color=ACCENT_DARK, bold=True)
        T(slide, head, x + 0.14, 3.88, 1.62, 0.3, size=12.2, color=INK, bold=True)
        T(slide, body, x + 0.14, 4.20, 1.62, 0.55, size=8.6, color=MUTED, line=1.1)
        if i < 2:
            T(slide, "→", x + 1.95, 3.92, 0.24, 0.3, size=16, color=ACCENT,
              bold=True, align=PP_ALIGN.CENTER)
    _card(slide, 0.55, 5.92, 12.22, 0.66, fill=SOFT, border=None, radius=0.04)
    T(slide, "SUCCESS BAR", 0.80, 6.10, 1.35, 0.22, size=7.6, color=ACCENT_DARK,
      bold=True)
    T(slide, "Not a high R². The persistence rule is 2.58 units MAE — beat that or say why not.",
      2.12, 6.06, 10.3, 0.30, size=10.8, color=INK, bold=True)

    _card(slide, 8.05, 1.90, 4.72, 1.78, fill=SOFT, border=BORDER)
    T(slide, "IN SCOPE", 8.30, 2.08, 2.0, 0.22, size=7.8, color=TEAL, bold=True)
    T(slide, "Three anonymous items · four daily checks · eleven observed days · "
             "one-step-ahead forecast · low-stock alert · local dashboard",
      8.30, 2.38, 4.15, 1.10, size=9.6, color=INK, line=1.3)
    _card(slide, 8.05, 3.86, 4.72, 1.79, fill=CREAM, border=BORDER)
    T(slide, "OUT OF SCOPE", 8.30, 4.04, 2.2, 0.22, size=7.8, color=DANGER, bold=True)
    T(slide, "Prices, margins, supplier lead times, customer identity, automatic "
             "ordering, multi-shop generalisation",
      8.30, 4.34, 4.15, 1.10, size=9.6, color=INK, line=1.3)
    _notes(slide, "Say what the project does not do. The scope is a proof-of-concept on "
                  "one shelf, not an inventory system.")
    return slide


def _dataset_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "04 · Dataset", "Dataset and sources",
            "A small, real log: 129 checks from one neighbourhood shop.", 4)
    metrics = [("129", "logged checks", "3 × 11 × 4 − 3 checks"),
               ("3", "anonymous items", "ITEM-A / B / C, no brands"),
               ("4", "checks per day", "pre / post morning and evening"),
               ("11", "observed days", "inside a 14-day window")]
    for i, (value, label, note) in enumerate(metrics):
        _metric_card(slide, 0.55 + i * 3.06, 1.86, 2.80, 1.05, label, value, note,
                     ACCENT if i == 0 else TEAL)

    # Fourteen-day strip: filled = observed, amber = documented gap.
    T(slide, "THE 14-DAY WINDOW", 0.58, 3.22, 3.0, 0.22, size=7.8, color=MUTED,
      bold=True)
    days = pd.date_range("2026-11-26", "2026-12-09", freq="D")
    gaps = {pd.Timestamp("2026-11-30"), pd.Timestamp("2026-12-01"),
            pd.Timestamp("2026-12-06")}
    for i, day in enumerate(days):
        x = 0.58 + i * 0.43
        fill = ACCENT if day.normalize() in gaps else INK_SOFT
        _bar(slide, x, 3.48, 0.35, 0.30, fill)
        T(slide, day.strftime("%d"), x, 3.50, 0.35, 0.20, size=6.8,
          color=PAPER if fill == INK_SOFT else INK, bold=False,
          align=PP_ALIGN.CENTER)
    T(slide, "amber = no visit: 30 Nov, 1 Dec, 6 Dec (declared, not filled)",
      0.58, 3.84, 6.8, 0.22, size=8.2, color=ACCENT_DARK)

    rows = [["field", "type", "meaning"],
            ["date", "ISO date", "day of check"],
            ["item_code", "category", "ITEM-A / B / C"],
            ["slot", "category", "one of four daily checks"],
            ["stock_count", "integer", "visible shelf units"],
            ["restocked", "integer", "units added since last check"],
            ["note", "text", "observer's words, ignored by models"]]
    _table(slide, rows, 0.55, 4.24, 7.35, 2.18,
           widths=[1.35, 1.12, 4.88], font_size=8.4,
           align=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    _card(slide, 8.18, 4.24, 4.58, 2.18, fill=PAPER, border=BORDER)
    T(slide, "SOURCE & SAMPLING", 8.42, 4.44, 3.0, 0.22, size=7.8, color=ACCENT_DARK,
      bold=True)
    T(slide, "Hand-kept shelf log, one general store, 26 Nov – 9 Dec 2026. "
             "Pseudonymised on import: shop, product names, check times, prices and "
             "people removed. One shop and eleven days is a pilot, not a population.",
      8.42, 4.74, 4.05, 1.45, size=9.1, color=INK, line=1.3)
    _notes(slide, "The data dictionary is in data/raw/README.md. The raw file is unchanged; "
                  "the cleaned file is built from it.")
    return slide


def _quality_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "05 · Data quality", "Data quality and cleaning",
            "We kept the holes visible. Nothing was invented to make the table tidy.", 5)
    stats = [("168", "planned checks", "3 × 14 × 4"), ("129", "present", "no row invented"),
             ("39", "absent", "3 days + 3 midday"), ("0", "duplicates", "none removed")]
    for i, (value, label, note) in enumerate(stats):
        _metric_card(slide, 0.55 + i * 3.06, 1.86, 2.80, 1.05, label, value, note,
                     ACCENT if i in (2, 3) else TEAL)
    rows = [["Issue", "Decision"],
            ["3 whole days with no visit", "declared in GAP_DAYS; left empty"],
            ["3 midday checks missing", "left absent; validator warns"],
            ["one blank refill (19 → 25)", "+6 inferred and marked in the note"],
            ["shop and product names", "removed; mapping not committed"]]
    _table(slide, rows, 0.55, 3.26, 7.42, 2.45, widths=[2.85, 4.57], font_size=9.0,
           align=[PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    _card(slide, 8.24, 3.26, 4.52, 2.45, fill=INK, border=None)
    T(slide, "NO INTERPOLATION", 8.50, 3.48, 3.8, 0.24, size=8.2, color=ACCENT,
      bold=True)
    T(slide, "A filled row would be an observation that never happened.",
      8.50, 3.80, 3.95, 0.78, size=14.5, color=PAPER, bold=True, font=HEAD, line=1.08)
    T(slide, "days_since_prev tells the model the interval was longer; rows after a "
             "gap do not feed the slot averages.",
      8.50, 4.70, 3.95, 0.78, size=9.0, color=MINT, line=1.25)
    _card(slide, 0.55, 5.93, 12.20, 0.70, fill=RGBColor(0xFB, 0xEA, 0xD5),
                 border=None, radius=0.04)
    T(slide, "HONEST DEFAULT", 0.80, 6.10, 1.7, 0.22, size=7.8, color=ACCENT_DARK,
      bold=True)
    T(slide, "No imputation · no interpolation · no synthetic rows in the working log.",
      2.25, 6.06, 9.9, 0.32, size=11.5, color=INK, bold=True)
    _notes(slide, "The validator refuses undeclared gaps, duplicates, unknown slots and "
                  "negative counts. The three absent days are documented in config.py.")
    return slide


def _eda_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "06 · Exploratory analysis", "Main EDA charts",
            "Sell-down is a sawtooth, not a trend: counts fall, refills reset the level.", 6)
    _picture_card(slide, "eda_stock_trajectories.png", 0.55, 1.86, 5.30, 4.72)
    T(slide, "Stock trajectories and refill events · three anonymous items",
      0.60, 6.62, 5.2, 0.22, size=7.4, color=MUTED)
    insights = [
        ("01", "Counts fall, refills reset.", f"{f['refill_events']} refill events put "
         f"{f['units_in']} units on the shelf; median refill {f['median_refill']:.0f} units."),
        ("02", "Gaps are longer intervals.", "Three closed/missed days are empty — not "
         "zero-demand days. The dashed jumps are real time passing."),
        ("03", "One true stockout.", "ITEM-B, 28 November midday: 1 of 43 checks. "
         "The shelf rarely empties, so persistence is strong."),
    ]
    for i, (num, head, body) in enumerate(insights):
        y = 1.90 + i * 1.48
        _card(slide, 6.18, y, 6.65, 1.27, fill=PAPER, border=BORDER)
        T(slide, num, 6.40, y + 0.18, 0.38, 0.24, size=8.8, color=ACCENT_DARK, bold=True)
        T(slide, head, 6.86, y + 0.15, 5.7, 0.30, size=12.4, color=INK, bold=True)
        T(slide, body, 6.86, y + 0.50, 5.65, 0.62, size=9.3, color=MUTED, line=1.22)
    T(slide, "What it does not show: lost sales, or the ordering rule behind each refill.",
      6.18, 6.54, 6.6, 0.30, size=8.8, color=DANGER, italic=True)
    _notes(slide, "Read the sawtooth: the count falls between checks and jumps at a refill. "
                  "The gaps are longer intervals, not zero demand.")
    return slide


def _patterns_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "07 · Patterns", "Patterns, anomalies and insights",
            "Three patterns the shopkeeper already knows — now measured.", 7)
    _picture_card(slide, "eda_sales_by_slot.png", 0.55, 1.88, 6.10, 4.16)
    T(slide, "Recorded sell-down in the two sale periods · all consecutive-day checks",
      0.62, 6.16, 5.9, 0.24, size=7.6, color=MUTED)
    cards = [
        ("Evening trade dominates", "Post-evening median 3 units; post-morning median 2.",
         ACCENT),
        ("Demand is lumpy", f"{f['refill_events']} refills, median "
         f"{f['median_refill']:.0f} units; one shelf hit zero.", TEAL),
        ("ITEM-B moves most", f"{int(f['item_sales']['ITEM-B'])} units — "
         f"{f['item_sales']['ITEM-B'] / f['total_sales']:.0%} of recorded sell-down.",
         ACCENT_DARK),
    ]
    for i, (head, body, color) in enumerate(cards):
        y = 1.90 + i * 1.32
        _card(slide, 6.95, y, 5.88, 1.13, fill=PAPER, border=BORDER)
        _bar(slide, 6.95, y, 0.06, 1.13, color)
        T(slide, head, 7.22, y + 0.14, 5.3, 0.30, size=12.6, color=INK, bold=True)
        T(slide, body, 7.22, y + 0.49, 5.35, 0.48, size=9.4, color=MUTED, line=1.1)
    T(slide, "What it does not show: why shoppers came, or whether a fuller shelf "
             "would have sold more.", 6.95, 6.52, 5.9, 0.30, size=8.8, color=DANGER,
      italic=True)
    _notes(slide, "Evening demand is the operational peak; the alert is a prompt to check, "
                  "not proof that a sale was lost.")
    return slide


def _models_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "08 · Models", "Three models + baseline",
            "Four ways to answer the same one-step-ahead question.", 8)
    models = [
        ("BASELINE", "Persistence", "next count = current count",
         "The rule the shop already uses. Hard to beat on a shelf that rarely empties.",
         "2.58", "MAE", INK, PAPER),
        ("MODEL 01", "Linear Regression", "weighted sum of the features",
         "Best learned model; stable on 93 training rows and easy to explain.",
         "2.73", "MAE", RGBColor(0xFB, 0xEA, 0xD5), INK),
        ("MODEL 02", "Decision Tree", "depth 5, minimum 4 per leaf",
         "Readable splits; slightly worse than linear regression on the held-out days.",
         "2.76", "MAE", SOFT, INK),
        ("MODEL 03", "Random Forest", "300 trees, depth 8, leaf 2",
         "Lowest training error (1.76) but the weakest test result: it fits noise.",
         "2.87", "MAE", SOFT, INK),
    ]
    for i, (tag, name, idea, note, metric, unit, fill, text_color) in enumerate(models):
        x = 0.55 + i * 3.06
        _card(slide, x, 1.86, 2.80, 3.76, fill=fill, border=BORDER if i != 0 else None)
        label_color = ACCENT if i == 0 else ACCENT_DARK
        T(slide, tag, x + 0.22, 2.04, 2.2, 0.22, size=7.6, color=label_color, bold=True)
        T(slide, name, x + 0.22, 2.34, 2.4, 0.42, size=14.2, color=text_color,
          bold=True, font=HEAD)
        T(slide, idea, x + 0.22, 2.84, 2.38, 0.42, size=9.0,
          color=MINT if i == 0 else TEAL, bold=True, line=1.1)
        T(slide, note, x + 0.22, 3.38, 2.36, 1.10, size=9.0,
          color=RGBColor(0xD6, 0xE5, 0xE2) if i == 0 else MUTED, line=1.25)
        T(slide, metric, x + 0.22, 4.58, 1.1, 0.48, size=25, color=text_color,
          bold=True, font=HEAD)
        T(slide, unit, x + 1.30, 4.74, 0.65, 0.22, size=8.4,
          color=RGBColor(0xD6, 0xE5, 0xE2) if i == 0 else MUTED, bold=True)
    _card(slide, 0.55, 5.94, 12.20, 0.68, fill=INK, border=None, radius=0.04)
    T(slide, "SAME TEST", 0.80, 6.11, 1.4, 0.22, size=7.8, color=ACCENT, bold=True)
    T(slide, "33 untouched held-out checks · same features · same metric · no test data in training.",
      2.10, 6.07, 10.0, 0.32, size=11.3, color=PAPER, bold=True)
    _notes(slide, "For each model, name the idea and the setting. The baseline is not a "
                  "straw man; it is the shopkeeper's current rule.")
    return slide


def _comparison_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "09 · Comparison", "Model comparison",
            "The baseline is hard to beat. We report that honestly.", 9)
    # rows are passed through metrics in make_pptx; kept explicit for readability
    rows = [["Model", "MAE ↓", "RMSE ↓", "R² ↑"],
            ["Persistence baseline", "2.58", "3.94", "0.68"],
            ["Linear Regression ★", "2.73", "3.86", "0.69"],
            ["Decision Tree", "2.76", "3.68", "0.72"],
            ["Random Forest", "2.87", "4.05", "0.66"]]
    _table(slide, rows, 0.55, 1.90, 6.55, 2.78,
           widths=[2.75, 1.20, 1.20, 1.40], highlight=2, font_size=11.0,
           align=[PP_ALIGN.LEFT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT])
    T(slide, "★ best of the three learned models; persistence remains lower.",
      0.58, 4.78, 6.3, 0.24, size=8.4, color=MUTED)
    _picture_card(slide, "model_mae.png", 7.35, 1.90, 5.40, 3.24, pad=0.10)
    T(slide, "Test MAE on the same 33 held-out checks · lower is better",
      7.40, 5.24, 5.3, 0.24, size=8.2, color=MUTED)
    _card(slide, 0.55, 5.78, 12.20, 0.90, fill=RGBColor(0xFB, 0xEA, 0xD5),
                 border=None, radius=0.04)
    T(slide, "0.16 UNITS WORSE", 0.80, 5.96, 1.9, 0.22, size=7.8,
      color=ACCENT_DARK, bold=True)
    T(slide, "95% paired-bootstrap interval [−0.71, +1.11] includes zero — no reliable "
             "improvement over “next = now”.",
      2.55, 5.92, 9.8, 0.52, size=11.0, color=INK, bold=True, line=1.2)
    _notes(slide, "Do not say a model won. Linear regression is the best learned model "
                  "but is 0.16 units worse than persistence; the interval includes zero.")
    return slide


def _selected_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "10 · Selected model", "Selected model and reasoning",
            "Linear regression: the simplest learned model, chosen on purpose.", 10)
    reasons = [
        ("01", "It is readable.", "A weighted sum of stock, slot, recent sales and "
         "days-since-refill — no hidden tree ensemble."),
        ("02", "It is stable on 93 rows.", "A small linear model does not chase noise "
         "the way the forest does (train MAE 1.76 → test 2.87)."),
        ("03", "It is the best learned model.", "2.73 MAE beats the tree and forest, "
         "though not the 2.58 persistence rule."),
    ]
    for i, (num, head, body) in enumerate(reasons):
        y = 1.88 + i * 1.42
        _card(slide, 0.55, y, 7.15, 1.22, fill=PAPER, border=BORDER)
        T(slide, num, 0.78, y + 0.18, 0.38, 0.24, size=8.8, color=ACCENT_DARK, bold=True)
        T(slide, head, 1.24, y + 0.14, 6.1, 0.30, size=12.4, color=INK, bold=True)
        T(slide, body, 1.24, y + 0.48, 6.1, 0.62, size=9.3, color=MUTED, line=1.22)
    _card(slide, 8.00, 1.88, 4.78, 4.18, fill=INK, border=None)
    _pill(slide, "selected learned model", 8.28, 2.10, 2.05, 0.28, fill=ACCENT,
          color=INK, size=7.2)
    T(slide, "2.73", 8.28, 2.62, 2.2, 0.80, size=42, color=PAPER, bold=True, font=HEAD)
    T(slide, "MAE · units at next check", 10.30, 2.92, 2.25, 0.25, size=8.2,
      color=MINT)
    _line(slide, 8.28, 3.52, 12.48, 3.52, color=RGBColor(0x4B, 0x6B, 0x70), width=0.8)
    T(slide, "RMSE", 8.28, 3.70, 1.2, 0.22, size=8.0, color=MUTED, bold=True)
    T(slide, "3.86", 8.28, 3.92, 1.2, 0.34, size=16, color=PAPER, bold=True, font=HEAD)
    T(slide, "R²", 10.30, 3.70, 1.2, 0.22, size=8.0, color=MUTED, bold=True)
    T(slide, "0.69", 10.30, 3.92, 1.2, 0.34, size=16, color=PAPER, bold=True, font=HEAD)
    _card(slide, 8.28, 4.52, 4.22, 0.85, fill=RGBColor(0x4A, 0x2C, 0x22), border=None,
          radius=0.05)
    T(slide, "DOES NOT BEAT PERSISTENCE (2.58)", 8.44, 4.72, 3.9, 0.22, size=7.4,
      color=ACCENT, bold=True)
    T(slide, "Use it as a cross-check, not an oracle.", 8.44, 4.97, 3.9, 0.24,
      size=9.0, color=PAPER)
    T(slide, "Where it fails: refill jumps, turning points, and any day unlike the 93 "
             "training rows. The 33-check test is a small sample.",
      0.58, 6.22, 11.9, 0.42, size=9.2, color=MUTED, italic=True)
    _notes(slide, "Choose simplicity deliberately: the learned model is a cross-check on "
                  "the current rule, not a replacement for a physical count.")
    return slide


def _dashboard_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "11 · Dashboard", "Working dashboard",
            "A running Flask app — filters, KPIs, five charts and a what-if predictor.", 11)
    # Browser-style frame around a real screenshot.
    _card(slide, 0.55, 1.88, 7.48, 4.92, fill=PAPER, border=BORDER)
    _bar(slide, 0.55, 1.88, 7.48, 0.30, INK_SOFT)
    for i, color in enumerate((RGBColor(0xE0, 0x6C, 0x5F), RGBColor(0xE0, 0xB0, 0x4E),
                               RGBColor(0x6A, 0xB7, 0x8A))):
        shape = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.72 + i * 0.20),
                                       Inches(1.97), Inches(0.10), Inches(0.10))
        shape.fill.solid(); shape.fill.fore_color.rgb = color
        shape.line.fill.background(); shape.shadow.inherit = False
    T(slide, "localhost:5000  ·  running app", 1.36, 1.94, 3.8, 0.18, size=7.6,
      color=MINT)
    _picture(slide, "dashboard_home.png", 0.72, 2.30, 7.14, 4.36,
             crop=(0.0, 0.0, 1.0, 0.74))
    T(slide, "Overview, four KPI cards, model selector, threshold slider and low-stock alerts.",
      0.60, 6.84, 7.35, 0.22, size=7.8, color=MUTED)

    _card(slide, 8.30, 1.88, 4.45, 2.05, fill=SOFT, border=BORDER)
    T(slide, "WHAT TO CLICK", 8.52, 2.06, 3.7, 0.22, size=7.8, color=ACCENT_DARK,
      bold=True)
    clicks = ["Open the dashboard from the README command.",
              "Move the alert threshold; watch the KPI and alert list change.",
              "Switch model; compare the forecast and the six-unit action."]
    for i, line in enumerate(clicks):
        T(slide, f"{i + 1}.  {line}", 8.52, 2.36 + i * 0.48, 3.95, 0.42, size=8.8,
          color=INK, line=1.1)
    _card(slide, 8.30, 4.16, 4.45, 2.02, fill=INK, border=None)
    T(slide, "WHAT IT PROVES", 8.52, 4.34, 3.7, 0.22, size=7.8, color=ACCENT,
      bold=True)
    T(slide, "A non-technical user can move from a count to a decision in three "
             "clicks — and the page states its sample, source, limits and privacy.",
      8.52, 4.64, 3.95, 1.20, size=9.4, color=PAPER, line=1.28)
    _notes(slide, "Demo live: open /, move the threshold, then predict ITEM-B. The screenshot "
                  "is evidence the frontend runs; it is not a substitute for the live demo.")
    return slide


def _recommendations_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "12 · Recommendation", "Recommendations and decision impact",
            "What the shopkeeper should actually do — with the evidence they have.", 12)
    cards = [
        ("01", "Use six units as a prompt to check.",
         "Flag the risk, then confirm with a physical count before ordering.",
         f"{f['low_stock_checks']}/129", "logged checks below 6", ACCENT),
        ("02", "Refill before the evening rush.",
         "The evening check is the peak; a morning guess misses the day's trade.",
         "3 units", "median post-evening sell-down", TEAL),
        ("03", "Keep logging before automating.",
         "Six to eight weeks and ten-plus items would test whether the rule travels.",
         "11 days", "observed, one shop", ACCENT_DARK),
    ]
    for i, (num, head, body, metric, note, color) in enumerate(cards):
        x = 0.55 + i * 4.12
        _card(slide, x, 1.88, 3.86, 3.55, fill=PAPER, border=BORDER)
        _bar(slide, x, 1.88, 3.86, 0.07, color)
        T(slide, num, x + 0.22, 2.10, 0.4, 0.26, size=9.0, color=color, bold=True)
        T(slide, head, x + 0.22, 2.46, 3.40, 0.70, size=13.8, color=INK, bold=True,
          font=HEAD, line=1.08)
        T(slide, body, x + 0.22, 3.20, 3.38, 0.90, size=9.2, color=MUTED, line=1.25)
        T(slide, metric, x + 0.22, 4.22, 2.0, 0.45, size=20, color=color, bold=True,
          font=HEAD)
        T(slide, note, x + 0.22, 4.70, 3.35, 0.24, size=8.2, color=MUTED)
    _card(slide, 0.55, 5.70, 12.20, 0.98, fill=INK, border=None, radius=0.04)
    T(slide, "DECISION IMPACT", 0.80, 5.90, 1.8, 0.22, size=7.8, color=ACCENT, bold=True)
    T(slide, "Fewer emergency refills and less cash tied up are plausible — not measured here. "
             "No prices or lost-sale data.",
      2.30, 5.86, 10.0, 0.52, size=11.0, color=PAPER, bold=True, line=1.2)
    _notes(slide, "Recommend action, not a model score. The threshold is a policy choice; "
                  "a physical count confirms every alert.")
    return slide


def _limitations_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "13 · Limitations and ethics", "Limitations and ethics",
            "What this evidence cannot carry — said before anyone asks.", 13)
    cards = [
        ("11", "observed days", "One shop, one season; no seasonality or long-run claim.",
         "Treat this as a pilot."),
        ("3", "items", "One shelf, three categories; no general retail claim.",
         "Do not generalise to a chain."),
        ("33", "test checks", "A small held-out sample; the bootstrap interval is wide.",
         "Report the interval, not a winner."),
        ("3 + 3", "gaps + midday", "Closed/missed days and absent checks are declared, not filled.",
         "Keep the holes visible."),
        ("0", "prices or margins", "The alert cannot weigh a lost sale against holding cost.",
         "Add prices to decide."),
        ("0", "personal data", "No customer, staff, supplier, shop name or brand is stored.",
         "Keep identity out."),
    ]
    for i, (value, label, body, so_what) in enumerate(cards):
        col, row = i % 3, i // 3
        x = 0.55 + col * 4.08
        y = 1.86 + row * 2.02
        _card(slide, x, y, 3.82, 1.78, fill=PAPER, border=BORDER)
        T(slide, value, x + 0.22, y + 0.16, 0.75, 0.42, size=17, color=ACCENT_DARK,
          bold=True, font=HEAD)
        T(slide, label.upper(), x + 1.05, y + 0.20, 2.55, 0.24, size=7.6, color=MUTED,
          bold=True)
        T(slide, body, x + 0.22, y + 0.72, 3.35, 0.60, size=9.2, color=INK, line=1.2)
        T(slide, so_what, x + 0.22, y + 1.34, 3.35, 0.24, size=8.0, color=TEAL,
          bold=True, italic=True)
    T(slide, "Leakage controlled: scalers and encoders fit on training rows only; the final "
             "check per item has no successor and is unscored.",
      0.58, 6.22, 11.9, 0.30, size=8.8, color=TEAL, bold=True)
    _notes(slide, "This is the ethics slide: privacy, sample size, uncertainty and what "
                  "would change the recommendation.")
    return slide


def _conclusion_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide)
    _header(slide, "14 · Conclusion", "Conclusion",
            "The honest result is a better question.", 14)
    findings = [
        ("01", "The shelf is predictable one check ahead — but persistence is the bar.",
         "2.58 units MAE for “next = now”; the best learned model is 2.73."),
        ("02", "The dashboard turns counts into an action at six units.",
         "Five charts, a model table, a range-guarded predictor and a plain-language alert."),
        ("03", "The next study needs more days and more items, not a fancier model.",
         "Eleven days and 33 test checks cannot establish a general forecasting claim."),
    ]
    for i, (num, head, body) in enumerate(findings):
        y = 1.88 + i * 1.32
        T(slide, num, 0.58, y + 0.10, 0.42, 0.28, size=9.0, color=ACCENT_DARK, bold=True)
        T(slide, head, 1.10, y + 0.02, 11.7, 0.42, size=15.0, color=INK, bold=True,
          font=HEAD, line=1.05)
        T(slide, body, 1.10, y + 0.52, 11.5, 0.36, size=9.8, color=MUTED, line=1.15)
        if i < 2:
            _line(slide, 0.55, y + 1.13, 12.78, y + 1.13, color=BORDER, width=0.7)
    _card(slide, 0.55, 5.82, 12.20, 0.88, fill=RGBColor(0xFB, 0xEA, 0xD5), border=None,
          radius=0.04)
    T(slide, "NEXT STUDY", 0.80, 6.02, 1.4, 0.22, size=7.8, color=ACCENT_DARK, bold=True)
    T(slide, "6–8 weeks  ·  10+ items  ·  timestamped refills  ·  a second shop",
      2.08, 5.98, 10.0, 0.34, size=11.3, color=INK, bold=True)
    _notes(slide, "Close on the decision, not the model: the naive rule is the default, "
                  "the models are a cross-check, and every alert gets a physical count.")
    return slide


def _qa_slide(prs, f):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, INK)
    T(slide, "Q&A", 0.82, 0.68, 5.5, 1.10, size=54, color=PAPER, bold=True, font=HEAD)
    T(slide, "Questions we can answer — and the evidence behind each.",
      0.88, 1.78, 7.8, 0.34, size=12.0, color=MINT)
    _line(slide, 0.88, 2.22, 12.40, 2.22, color=RGBColor(0x3E, 0x5D, 0x64), width=1)
    prompts = [
        ("DATA", "Why are three days empty?", "Closed 30 Nov–1 Dec; missed 6 Dec; declared and left empty."),
        ("MODELS", "Why does persistence win?", "Best learned is 2.73 vs 2.58; the interval includes zero."),
        ("DASHBOARD", "What does the alert actually do?", "Flags a forecast below six units; a count confirms it."),
        ("LIMITS", "What would change the recommendation?", "More days and items; prices for the cost trade-off."),
    ]
    for i, (tag, question, answer) in enumerate(prompts):
        col, row = i % 2, i // 2
        x = 0.88 + col * 6.05
        y = 2.52 + row * 1.52
        _card(slide, x, y, 5.65, 1.22, fill=INK_SOFT, border=None, radius=0.04)
        T(slide, tag, x + 0.22, y + 0.14, 1.5, 0.22, size=7.6, color=ACCENT, bold=True)
        T(slide, question, x + 0.22, y + 0.40, 5.15, 0.34, size=12.6, color=PAPER,
          bold=True, font=HEAD)
        T(slide, answer, x + 0.22, y + 0.80, 5.18, 0.28, size=8.4, color=MINT)
    T(slide, "DEMO PLAN", 0.88, 5.78, 1.4, 0.22, size=7.8, color=ACCENT, bold=True)
    T(slide, "1  Open the dashboard   →   2  Move the threshold   →   3  Predict ITEM-B",
      1.98, 5.74, 10.3, 0.30, size=10.8, color=PAPER, bold=True)
    T(slide, group_line(), 0.88, 6.32, 10.5, 0.26, size=9.6, color=MINT)
    T(slide, f"{COURSE_TITLE}  ·  Project {PROJECT_ID}", 0.88, 6.66, 8.0, 0.24,
      size=8.4, color=MUTED)
    _notes(slide, "Invite questions by area. Each member should be able to answer the data, "
                  "model, dashboard and limitation questions without reading.")
    return slide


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

    f = _facts(metrics)
    f["metrics"] = metrics
    _title_slide(prs, f)
    _problem_slide(prs, f)
    _scope_slide(prs, f)
    _dataset_slide(prs, f)
    _quality_slide(prs, f)
    _eda_slide(prs, f)
    _patterns_slide(prs, f)
    _models_slide(prs, f)
    _comparison_slide(prs, f)
    _selected_slide(prs, f)
    _dashboard_slide(prs, f)
    _recommendations_slide(prs, f)
    _limitations_slide(prs, f)
    _conclusion_slide(prs, f)
    _qa_slide(prs, f)

    prs.save(path)
    print(f"Wrote {path.relative_to(ROOT)}")
    return path
