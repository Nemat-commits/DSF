"""Charts for the EDA and the model comparison."""

from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .config import FIGURE_DIR, LOW_STOCK_THRESHOLD, PROVENANCE_LABEL, ensure_dirs
from .dataset import describe, sale_slots

PALETTE = ["#D98E2B", "#2A6F6B", "#7FA99B", "#B4543C", "#5B7C99", "#C9A227",
           "#6B7C80", "#8E6BB7"]


def _colors(df: pd.DataFrame) -> dict[str, str]:
    """Stable colour per item, however many items the log has."""
    items = sorted(df["item_code"].unique())
    return {item: PALETTE[i % len(PALETTE)] for i, item in enumerate(items)}


def _save(fig: plt.Figure, name: str) -> None:
    ensure_dirs()
    path = FIGURE_DIR / name
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"  figure: {path.relative_to(FIGURE_DIR.parent.parent)}")


def plot_eda(df: pd.DataFrame) -> None:
    """Stock trajectories, sales by slot and restock frequency."""
    info = describe(df)
    colors = _colors(df)
    items = info["items"]
    fig, axes = plt.subplots(len(items), 1, figsize=(10, 3.2 * len(items)),
                             sharex=True, squeeze=False)
    axes = axes.ravel()
    for ax, item in zip(axes, items):
        part = df[df["item_code"] == item]
        ax.plot(part["date"], part["stock_count"], color=colors[item],
                marker="o", markersize=3, linewidth=1.6, label="count at check")
        refills = part[part["restocked"] > 0]
        ax.scatter(refills["date"], refills["stock_count"], marker="^", s=55,
                   color="#0E2430", zorder=5, label="restock recorded")
        ax.axhline(LOW_STOCK_THRESHOLD, linestyle="--", linewidth=1,
                   color="#B4543C", alpha=0.8, label="low-stock alert level")
        ax.set_ylabel("units on shelf")
        ax.set_title(f"{item} — {info['n_days']}-day stock trajectory "
                     f"({PROVENANCE_LABEL})")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8, loc="upper left")
    axes[-1].set_xlabel("check date")
    axes[-1].tick_params(axis="x", rotation=45)
    fig.suptitle("Shelf stock trajectories and restock events", fontsize=14,
                 fontweight="bold")
    fig.tight_layout()
    _save(fig, "eda_stock_trajectories.png")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    # A row that follows a closed day covers several days of trade; mixing it in
    # would make "units sold per sale period" mean three different things.
    # Include zero-sale checks: the median then describes an ordinary check,
    # not only the checks where something happened to sell.
    sale_rows = df[df["days_since_prev"] <= 1]
    slots = sale_slots(df)
    ax.boxplot([sale_rows.loc[sale_rows["slot"] == slot, "sales_since_prev"]
                for slot in slots],
               tick_labels=[s.replace("_", " ") for s in slots])
    ax.set_xlabel("sale period")
    ax.set_ylabel("units sold between checks")
    ax.set_title("Units sold per sale period (all consecutive-day checks)")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    _save(fig, "eda_sales_by_slot.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    counts = df[df["restocked"] > 0].groupby("item_code")["restocked"].agg(
        ["count", "sum"])
    counts = counts.reindex(info["items"]).fillna(0)
    ax.bar(counts.index, counts["count"],
           color=[colors[i] for i in counts.index])
    for i, (n, total) in enumerate(zip(counts["count"], counts["sum"])):
        ax.text(i, n + 0.2, f"{int(n)} refills\n{int(total)} units", ha="center",
                fontsize=9)
    ax.set_ylim(0, max(counts["count"]) + 3)
    ax.set_xlabel("anonymous item code")
    ax.set_ylabel("number of restock events")
    ax.set_title(f"Restock events recorded during the {info['n_days']} days")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    _save(fig, "eda_restocks.png")

    # Distribution, not just the trajectory: the alert level has to work for
    # shelves of different sizes, so the spread per item matters.
    fig, ax = plt.subplots(figsize=(8, 4.4))
    data = [df.loc[df["item_code"] == item, "stock_count"] for item in items]
    bp = ax.boxplot(data, tick_labels=items, patch_artist=True, widths=0.55)
    for patch, item in zip(bp["boxes"], items):
        patch.set_facecolor(colors[item])
        patch.set_alpha(0.55)
    rng = np.random.default_rng(7)
    for i, (item, values) in enumerate(zip(items, data), start=1):
        jitter = rng.uniform(-0.14, 0.14, size=len(values))
        ax.scatter(i + jitter, values, s=14, color=colors[item], alpha=0.65,
                   edgecolors="white", linewidths=0.4, zorder=3)
    ax.axhline(LOW_STOCK_THRESHOLD, color="#c0392b", linestyle="--", linewidth=1.2,
               label=f"{LOW_STOCK_THRESHOLD}-unit alert level")
    ax.set_xlabel("anonymous item code")
    ax.set_ylabel("units visible on the shelf")
    ax.set_title("Distribution of shelf counts by item (one point per check)")
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    _save(fig, "eda_stock_distribution.png")

    # Do high shelves sell more between checks? If not, repeating today's count
    # is a strong baseline, which is exactly what the holdout shows.
    fig, ax = plt.subplots(figsize=(8, 4.6))
    pairs = df[(df["days_since_prev"] <= 1) & (df["sales_since_prev"] >= 0)]
    for item in items:
        part = pairs[pairs["item_code"] == item]
        ax.scatter(part["stock_count"], part["sales_since_prev"], s=26,
                   color=colors[item], alpha=0.72, edgecolors="white",
                   linewidths=0.4, label=item)
    ax.set_xlabel("units on the shelf at this check")
    ax.set_ylabel("units sold before the next check")
    ax.set_title("Shelf level vs. units sold (consecutive-day intervals only)")
    ax.legend(fontsize=8, title="item")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    _save(fig, "eda_stock_vs_sales.png")

    # Daily demand: the decision operates at the day level, and the empty days
    # must not be drawn as zero-demand days.
    daily = (df[df["days_since_prev"] <= 1]
             .groupby(pd.to_datetime(df["date"]).dt.date)["sales_since_prev"].sum()
             .sort_index())
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.bar([str(day) for day in daily.index], daily.to_numpy(), color="#3a86b7",
           edgecolor="white")
    for i, value in enumerate(daily.to_numpy()):
        ax.text(i, value + 0.7, f"{int(value)}", ha="center", fontsize=7.5)
    ax.set_xlabel("observed date (closed or missed days are absent, not zero)")
    ax.set_ylabel("units sold during the day")
    ax.set_title("Units sold per observed day, all three items")
    ax.tick_params(axis="x", rotation=45)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    _save(fig, "eda_daily_sales.png")


def plot_results(df: pd.DataFrame, predictions: pd.DataFrame,
                 metrics: dict) -> None:
    """Model MAE, forecasts against actual counts and residual distribution."""
    names = list(metrics["models"])
    maes = [metrics["models"][n]["mae"] for n in names]
    pretty = {"linear_regression": "Linear regression",
              "decision_tree": "Decision tree", "random_forest": "Random forest"}
    labels = [pretty.get(name, name.replace("_", " ")) for name in names]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    bars = ax.bar(labels, maes, color=["#2A6F6B", "#D98E2B", "#7FA99B"][:len(names)])
    baseline = metrics["baseline_persistence"]["mae"]
    ax.axhline(baseline, color="#6B7C80", linestyle="--", linewidth=1.5,
               label=f"persistence baseline MAE = {baseline:.2f}")
    for bar, value in zip(bars, maes):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.05,
                f"{value:.2f}", ha="center", fontweight="bold")
    ax.set_xlabel("model")
    ax.set_ylabel("MAE on held-out days (units)")
    ax.set_title("Model comparison — lower is better")
    ax.legend(fontsize=9)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    _save(fig, "model_mae.png")

    best = metrics["best_model"]
    colors = _colors(predictions)
    items = sorted(predictions["item_code"].unique())
    fig, axes = plt.subplots(len(items), 1, figsize=(11, 3 * len(items)),
                             squeeze=False)
    axes = axes.ravel()
    for ax, item in zip(axes, items):
        part = predictions[predictions["item_code"] == item]
        x = list(range(len(part)))
        ax.plot(x, part["actual"], color="#222222", marker="o", markersize=3,
                label="actual next count")
        ax.plot(x, part[best], color=colors[item], marker="x", markersize=4,
                label=f"{best} forecast")
        ax.axhline(LOW_STOCK_THRESHOLD, color="#B4543C", linestyle=":",
                   linewidth=1, label="low-stock threshold")
        ax.set_xlabel("held-out check (chronological)")
        ax.set_ylabel("units")
        ax.set_title(item)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)
        # One tick per held-out day, not per check: 33 date labels on one axis
        # are unreadable and hide the day boundaries the split is about.
        labels = list(part["date"])
        ticks = [i for i in x if i == 0 or labels[i] != labels[i - 1]]
        ax.set_xticks(ticks)
        ax.set_xticklabels([labels[i] for i in ticks], fontsize=8)
    fig.suptitle("Held-out days: actual vs. forecast shelf counts", fontweight="bold")
    fig.tight_layout()
    _save(fig, "actual_vs_predicted.png")

    residuals = predictions[best] - predictions["actual"]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(residuals, bins=20, color="#3a86b7", edgecolor="white")
    ax.axvline(0, color="#c0392b", linestyle="--")
    ax.set_xlabel("forecast error (predicted - actual) units")
    ax.set_ylabel("checks")
    ax.set_title(f"Residual distribution — {best}")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    _save(fig, "residuals.png")
