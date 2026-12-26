"""Draw the README charts from the latest results in PostgreSQL.

Needs matplotlib (pip install matplotlib). Run it with:
python -m docs.make_charts
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from etl.load import get_db

IMAGES = Path(__file__).resolve().parent / "images"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, RED = "#257de0", "#f47230", "#dc3c3d"
ENGINE, SENSOR = 34, "sensor_11"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "text.color": INK,
        "axes.edgecolor": GRID,
        "axes.labelcolor": MUTED,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
    }
)


def model_chart(db):
    metrics = pd.read_sql("SELECT * FROM latest_metrics ORDER BY test_rmse DESC", db)
    points = pd.read_sql("SELECT * FROM latest_predictions WHERE is_selected", db)

    figure, (left, right) = plt.subplots(
        1, 2, figsize=(11, 4.6), width_ratios=[1, 1.1], layout="constrained"
    )
    bars = left.barh(metrics["model"], metrics["test_rmse"], height=0.45, color=BLUE)
    left.bar_label(bars, fmt="%.2f", padding=5, color=INK)
    left.set_title("Test RMSE in cycles (lower is better)", pad=14)
    left.spines[["bottom", "left"]].set_visible(False)
    left.tick_params(length=0, labelcolor=INK)
    left.set_xticks([])
    left.margins(x=0.12)

    limit = 150
    right.plot([0, limit], [0, limit], color=MUTED, linewidth=1, linestyle="--")
    right.scatter(
        points["true_rul"], points["predicted_rul"],
        s=42, color=BLUE, edgecolor="white", linewidth=1,
    )
    right.annotate(
        "perfect prediction", (146, 146), xytext=(-4, 0), textcoords="offset points",
        ha="right", color=MUTED, fontsize=9,
    )
    right.set(
        xlim=(0, limit), ylim=(0, limit), xlabel="True cycles left",
        ylabel="Predicted cycles left",
    )
    right.set_title(f"{points['model'].iloc[0]}: 100 test engines", pad=14)
    right.grid(color=GRID, linewidth=0.8)
    right.set_axisbelow(True)
    right.tick_params(length=0)
    figure.savefig(IMAGES / "model-results.png", dpi=160)


def engine_chart(db):
    rows = pd.read_sql(
        "SELECT * FROM engine_detail WHERE engine_id = %(engine)s "
        "AND sensor = %(sensor)s ORDER BY cycle",
        db,
        params={"engine": ENGINE, "sensor": SENSOR},
    )
    past, future = rows[rows["reading"].notna()], rows[rows["forecast"].notna()]

    figure, axis = plt.subplots(figsize=(11, 4), layout="constrained")
    axis.plot(past["cycle"], past["reading"], color=BLUE, linewidth=1.6, label="Reading")
    axis.scatter(
        past["cycle"], past["anomaly_reading"], s=60, color=RED, edgecolor="white",
        linewidth=1, zorder=3, label="Z-score flag",
    )
    axis.fill_between(
        future["cycle"], future["lower"], future["upper"], color=ORANGE, alpha=0.2,
        linewidth=0, label="95% interval",
    )
    axis.plot(future["cycle"], future["forecast"], color=ORANGE, linewidth=2, label="Forecast")
    axis.set_title(f"Test engine {ENGINE}, sensor 11: readings, flags and 20-cycle forecast")
    axis.set_xlabel("Flight cycle")
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    axis.tick_params(length=0)
    axis.legend(frameon=False, loc="upper left", ncols=4)
    axis.margins(y=0.2)
    figure.savefig(IMAGES / "engine-forecast.png", dpi=160)


if __name__ == "__main__":
    db = get_db()
    model_chart(db)
    engine_chart(db)
    print(f"Saved the charts to {IMAGES}")
