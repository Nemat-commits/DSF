"""Smoke tests for the data, model and dashboard deliverables."""

import json

import joblib
import pandas as pd
from pypdf import PdfReader
from pptx import Presentation

from dsf.config import (FEATURE_COLUMNS, FEATURES_FULL, FIGURE_DIR, GAP_DAYS,
                        METRICS, MODEL_DIR, MODELLING_SET, PREDICTIONS, RAW_LOG,
                        REPORT_DIR, ROOT, TARGET)
from dsf.dashboard_app import create_app
from dsf.dataset import describe, normalise, validate, warnings
from dsf.features import build_features, split_chronologically


def test_raw_log_schema_and_size():
    df = pd.read_csv(RAW_LOG)
    assert list(df.columns) == ["date", "item_code", "slot", "stock_count",
                                "restocked", "note"]
    assert len(df) == 129
    assert df["item_code"].nunique() == 3
    assert df["slot"].nunique() == 4
    assert df["stock_count"].ge(0).all() and df["restocked"].ge(0).all()


def test_target_is_next_check():
    features = build_features()
    a = features[features["item_code"] == "ITEM-A"].sort_values(
        ["date", "slot_index"])
    assert a[TARGET].iloc[0] == a["stock_count"].iloc[1]
    assert a[TARGET].isna().sum() == 1  # final check has no successor
    assert set(FEATURE_COLUMNS).issubset(features.columns)


def test_chronological_split_and_metrics():
    features = build_features()
    train, test = split_chronologically(features, 4)
    assert train["date"].max() < test["date"].min()
    assert len(train) + len(test) == 126

    metrics = json.loads(METRICS.read_text(encoding="utf-8"))
    assert set(metrics["models"]) == {"linear_regression", "decision_tree",
                                      "random_forest"}
    assert metrics["best_model"] in metrics["models"]
    assert all(0 <= m["mae"] < 20 for m in metrics["models"].values())
    assert metrics["baseline_persistence"]["mae"] > 0
    # The report's split wording is generated from these fields, so they must
    # describe the committed log rather than a remembered run.
    assert metrics["low_stock_threshold"] == 6
    assert metrics["split"]["test_start_day"] > 0
    assert metrics["split"]["test_rows"] == len(pd.read_csv(PREDICTIONS))


def info_rows() -> int:
    """Row count of the committed working log, whatever it is."""
    return len(pd.read_csv(RAW_LOG))


def test_saved_artifacts_exist():
    for name in ("linear_regression", "decision_tree", "random_forest", "best_model"):
        assert (MODEL_DIR / f"{name}.joblib").is_file()
        assert joblib.load(MODEL_DIR / f"{name}.joblib") is not None
    log = pd.read_csv(RAW_LOG)
    assert len(pd.read_csv(MODELLING_SET)) == len(log)
    assert len(pd.read_csv(PREDICTIONS)) == 33
    assert len(log) == info_rows()
    assert (REPORT_DIR / "DSC293_Shelf_Stock_Forecast_Report.pdf").stat().st_size > 10_000
    assert (REPORT_DIR / "DSC293_Shelf_Stock_Forecast_Slides.pptx").stat().st_size > 10_000
    assert (ROOT / "docs" / "DATA_AUDIT.md").stat().st_size > 1_000
    assert (ROOT / "CONTRIBUTIONS.md").stat().st_size > 500
    assert len(list(FIGURE_DIR.glob("*.png"))) >= 11
    assert (FIGURE_DIR / "dashboard_home.png").is_file()
    assert (FIGURE_DIR / "dashboard_predict.png").is_file()


def test_group_cover_line_pairs_members_with_reg_numbers(monkeypatch):
    """The printed brief wants REG # and members; pair them, never mis-pair them."""
    from dsf import config

    monkeypatch.setattr(config, "GROUP_REG", "R-1, R-2")
    monkeypatch.setattr(config, "GROUP_MEMBERS", "A, B")
    assert config.group_line() == "Group: A (R-1) · B (R-2)"

    # Unequal lists must not be zipped into a false pairing.
    monkeypatch.setattr(config, "GROUP_REG", "R-1")
    monkeypatch.setattr(config, "GROUP_MEMBERS", "A, B")
    line = config.group_line()
    assert line.startswith("Group REG #: R-1")
    assert "A, B" in line

    monkeypatch.setattr(config, "GROUP_REG", "")
    monkeypatch.setattr(config, "GROUP_MEMBERS", "")
    assert "____" in config.group_line()


def test_scores_are_limited_to_measured_training_ranges():
    """The brief's optional fallback: no scoring outside the measured ranges."""
    metrics = json.loads(METRICS.read_text(encoding="utf-8"))
    ranges = metrics["train_stock_ranges"]
    assert set(ranges) == {"ITEM-A", "ITEM-B", "ITEM-C"}
    assert all({"stock_min", "stock_max", "restock_min", "restock_max"} <= set(r)
               for r in ranges.values())

    # The held-out days describe shelves the training window also measured.
    features = pd.read_csv(FEATURES_FULL)
    held_out = features[features[TARGET].notna() & (
        features["day_index"] >= metrics["split"]["test_start_day"])]
    for item, part in held_out.groupby("item_code"):
        bounds = ranges[item]
        assert part["stock_count"].min() >= bounds["stock_min"]
        assert part["stock_count"].max() <= bounds["stock_max"]

    client = create_app().test_client()
    inside = client.post("/api/predict", json={
        "item_code": "ITEM-A", "slot": "pre_morning",
        "stock_count": 10, "restocked": 0, "model": "linear_regression",
    })
    assert inside.status_code == 200
    assert inside.json["range"] == ranges["ITEM-A"]

    outside = client.post("/api/predict", json={
        "item_code": "ITEM-A", "slot": "pre_morning",
        "stock_count": 999, "restocked": 0, "model": "linear_regression",
    })
    assert outside.status_code == 422
    assert "outside" in outside.json["error"]

    too_much_refill = client.post("/api/predict", json={
        "item_code": "ITEM-A", "slot": "pre_morning",
        "stock_count": 10, "restocked": 999, "model": "linear_regression",
    })
    assert too_much_refill.status_code == 422


def test_dashboard_endpoints():
    client = create_app().test_client()
    assert client.get("/").status_code == 200
    metrics = client.get("/api/metrics").json
    assert metrics["best_model"] in metrics["models"]
    for model in ("linear_regression", "decision_tree", "random_forest",
                  "persistence"):
        r = client.get(f"/api/series?model={model}")
        assert r.status_code == 200 and len(r.json["points"]) > 100
    alerts = client.get("/api/alerts").json
    assert isinstance(alerts["alerts"], list)
    result = client.post("/api/predict", json={
        "item_code": "ITEM-B", "slot": "post_morning",
        "stock_count": 18, "restocked": 0, "model": "random_forest",
    })
    assert result.status_code == 200
    assert 0 <= result.json["predicted_remaining"] <= 100
    by_model = result.json["by_model"]
    assert set(by_model) == set(metrics["models"]) | {"persistence"}
    assert by_model["persistence"] == 18            # baseline is "next = now"
    assert isinstance(result.json["low_stock"], bool)


def test_working_log_is_clean_and_anonymised():
    log = pd.read_csv(RAW_LOG)
    assert list(log.columns)[:5] == ["date", "item_code", "slot", "stock_count",
                                     "restocked"]
    assert set(log["item_code"]) <= {f"ITEM-{c}" for c in "ABC"}
    assert not any(str(v).lower().startswith(("lays", "match box", "egg", "azan"))
                   for v in log.astype(str).values.ravel())
    assert len(log) == 129
    assert log["date"].nunique() == 11
    assert log["slot"].nunique() == 4
    assert log["stock_count"].ge(0).all() and log["restocked"].ge(0).all()
    assert validate(log) == []


def test_gaps_are_documented_not_ignored():
    """The three closed/missed days are excused only because they are declared."""
    log = pd.read_csv(RAW_LOG)
    undeclared = " ".join(validate(log, documented_gaps=set()))
    assert "no check at all" in undeclared          # the gap is real ...
    assert validate(log) == []                      # ... and declared in config
    declared = {pd.Timestamp(day).normalize() for day in GAP_DAYS}
    assert declared == {pd.Timestamp("2026-11-30"), pd.Timestamp("2026-12-01"),
                        pd.Timestamp("2026-12-06")}
    notes = " ".join(warnings(log))
    assert "calendar day(s) of the study window carry no checks" in notes
    assert "inside an observed day are absent" in notes
    assert "stock is 0" not in notes                # one stockout is not a warning


def test_report_meets_the_handbook_structure_and_length():
    """The report must be 8--15 pages and contain all twelve required sections."""
    reader = PdfReader(REPORT_DIR / "DSC293_Shelf_Stock_Forecast_Report.pdf")
    assert 8 <= len(reader.pages) <= 15
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    for heading in ("2. Abstract", "3. Introduction", "4. Dataset",
                    "5. Cleaning and preparation", "6. Exploratory analysis",
                    "7. Modelling", "8. Evaluation and comparison",
                    "9. Frontend dashboard", "10. Results and recommendations",
                    "11. Limitations", "12. Conclusion and references"):
        assert heading in text, heading
    for required in ("References", "External assistance and AI acknowledgement",
                     "Group: Nemat Ullah", "Instructor",
                     "DSC293 course instructor", "Semester"):
        assert required in text, required


def test_deck_has_fifteen_slides_in_the_handbook_order():
    prs = Presentation(REPORT_DIR / "DSC293_Shelf_Stock_Forecast_Slides.pptx")
    assert 10 <= len(prs.slides) <= 15
    titles = []
    for slide in prs.slides:
        texts = [shape.text_frame.text.split("\n")[0]
                 for shape in slide.shapes
                 if shape.has_text_frame and shape.text_frame.text.strip()]
        titles.append(texts[0] if texts else "")
    expected = ["Shelf Stock Level Forecast", "Problem statement",
                "Objective and scope", "Dataset and sources",
                "Data quality and cleaning", "Main EDA charts",
                "Patterns, anomalies and insights", "Three models + baseline",
                "Model comparison", "Selected model and reasoning",
                "Working dashboard", "Recommendations and decision impact",
                "Limitations and ethics", "Conclusion", "Q&A"]
    assert titles == expected
    # Four strong visuals (two EDA charts, MAE chart, dashboard shot) plus the
    # comparison table; every shape stays inside the 13.33 × 7.5 in canvas.
    assert sum(1 for slide in prs.slides for shape in slide.shapes
               if shape.shape_type == 13) == 4
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.left is None:
                continue
            assert shape.left >= 0 and shape.top >= 0
            assert shape.left + shape.width <= prs.slide_width
            assert shape.top + shape.height <= prs.slide_height


def test_compliance_documents_and_dashboard_charts():
    contributions = (ROOT / "CONTRIBUTIONS.md").read_text(encoding="utf-8")
    for name in ("Nemat Ullah", "Saud Akbar Khan", "Muhammad Waleed",
                 "FA23-BSE-088", "FA23-BSE-105", "FA23-BSE-081"):
        assert name in contributions
    html = create_app().test_client().get("/").get_data(as_text=True)
    # One interactive SVG plus four figure images = five frontend charts.
    assert html.count("<svg") >= 1
    assert html.count("<img ") >= 4
    assert "How to use this dashboard" in html
    assert "Project overview" in html


def _toy_log() -> pd.DataFrame:
    """A small log shaped like a real collection: 2 items, 2 slots, 6 days."""
    rows = []
    for item, start in (("ITEM-A", 30), ("ITEM-B", 12)):
        stock = start
        for day in pd.date_range("2027-02-01", periods=6):
            for slot, sold in (("pre_morning", 0), ("post_evening", 4)):
                stock = max(stock - sold, 3)
                restocked = 20 if stock <= 6 else 0
                stock += restocked
                rows.append({"date": day.date().isoformat(), "item_code": item,
                             "slot": slot, "stock_count": stock,
                             "restocked": restocked, "note": "toy"})
    return pd.DataFrame(rows)


def test_gap_rows_carry_their_interval_length():
    """A closed day must be visible as a longer interval, not a bumper sale."""
    toy = _toy_log()
    # Drop one whole day for both items: the shop was shut.
    toy = toy[toy["date"] != "2027-02-03"].reset_index(drop=True)
    features = build_features(normalise(toy))
    ordered = features[features["date"] > "2027-02-03"].sort_values(
        ["item_code", "day_index", "slot_index"])
    first_after_gap = ordered.groupby("item_code").head(1)
    assert (first_after_gap["days_since_prev"] == 2).all()
    assert features["days_since_prev"].max() <= 7


def test_a_differently_shaped_log_still_builds_features():
    """A real log need not have 3 items, 14 days or 4 slots."""
    toy = normalise(_toy_log())
    info = describe(toy)
    assert (info["n_items"], info["n_days"], info["n_slots"]) == (2, 6, 2)
    assert validate(toy) == []

    features = build_features(toy)
    assert features["day_index"].min() == 0            # counted from the log itself
    assert features["slot_index"].nunique() == 2       # no hard-coded four slots
    assert set(FEATURE_COLUMNS).issubset(features.columns)
    assert features[TARGET].notna().sum() == 2 * 6 * 2 - 2
    train, test = split_chronologically(features, 2)
    assert train["date"].max() < test["date"].min()


def test_validator_flags_a_hand_typed_mistake():
    broken = _toy_log()
    broken.loc[0, "stock_count"] = 0                   # refill that was never written
    broken.loc[1, "restocked"] = -5
    broken = pd.concat([broken, broken.iloc[[0]]], ignore_index=True)  # duplicate check
    problems = " ".join(validate(normalise(broken)))
    assert "duplicated" in problems
    assert "negative" in problems
    assert "without a recorded refill" in problems
    assert "no check at all" not in problems


def test_import_log_converts_a_handwritten_style_table(tmp_path):
    """The converter is what makes 'send me your log' true."""
    from dsf.import_log import convert

    source = tmp_path / "log.md"
    source.write_text(
        "| date | check slot | product | shelf count | refill | notes |\n"
        "| :--- | :--- | :--- | ---: | ---: | :--- |\n"
        "| 2026-12-01 | pre_morning | My Tea 95g | 12 | 0 | opening |\n"
        "| 2026-12-01 | midday | My Tea 95g | 8 | 0 | |\n"
        "| 2026-12-01 | pre_evening | My Tea 95g | 15 | 0 | refill not written |\n"
        "| 2026-12-01 | post_evening | My Tea 95g | 9 | 0 | |\n",
        encoding="utf-8",
    )
    log, mapping = convert(source, shift_days=0)

    assert list(log.columns) == ["date", "item_code", "slot", "stock_count",
                                 "restocked", "note"]
    assert mapping == {"My Tea 95g": "ITEM-A"}
    assert set(log["slot"]) == {"pre_morning", "post_morning", "pre_evening",
                                "post_evening"}          # midday renamed
    inferred = log[log["note"].str.contains("inferred")]
    assert len(inferred) == 1                          # 8 -> 15 with no refill written
    assert int(inferred["restocked"].iloc[0]) == 7
    assert validate(log) == []
