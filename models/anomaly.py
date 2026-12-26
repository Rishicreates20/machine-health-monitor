"""Anomaly detection: flag unusual readings in two different ways.

1. Rolling z-score: is ONE sensor far from what this engine showed recently?
2. Isolation Forest: is the COMBINATION of all sensors unusual for the fleet?

Run it with: python -m models.anomaly
"""

import pandas as pd
from sklearn.ensemble import IsolationForest
from sqlalchemy import text

from etl.load import create_tables, get_db
from models.data import read_readings, sensor_columns

WINDOW = 20  # cycles of history each reading is compared with
Z_LIMIT = 3  # flag readings more than this many standard deviations away
IFOREST_SHARE = 0.01  # share of training rows the Isolation Forest flags

KEYS = ["split", "engine_id", "cycle"]
OUTPUT_COLUMNS = KEYS + ["sensor", "score", "method"]


def rolling_z_scores(readings, sensors, window=WINDOW):
    """Score each reading against the same engine's previous `window` cycles.

    shift(1) leaves the current reading out of its own average. Otherwise a
    spike would pull the mean and the deviation towards itself and partly hide.
    The first `window` cycles have too little history, so they get no score.
    """
    engines = readings.groupby(["split", "engine_id"], sort=False)
    scores = readings[KEYS].copy()
    for sensor in sensors:
        previous = engines[sensor].shift(1)
        rolling = previous.groupby(
            [readings["split"], readings["engine_id"]], sort=False
        ).rolling(window)
        mean = rolling.mean().droplevel([0, 1])
        std = rolling.std().droplevel([0, 1])
        # A window that never moved has no spread to measure against. The tiny
        # limit, not 0, is there because rolling sums leave rounding dust.
        std = std.where(std > 1e-6)
        scores[sensor] = (readings[sensor] - mean) / std
    return scores


def find_zscore_anomalies(readings, sensors):
    """Return one row for every sensor reading beyond the z-score limit."""
    scores = rolling_z_scores(readings, sensors)
    long = scores.melt(id_vars=KEYS, var_name="sensor", value_name="score")
    return long[long["score"].abs() > Z_LIMIT].assign(method="zscore")


def find_iforest_anomalies(readings, sensors):
    """Return one row for every cycle whose sensors look odd together.

    The forest learns from training engines only and then scores all engines.
    It judges the whole row, so `sensor` is "all". A higher score is odder.
    """
    train = readings.loc[readings["split"] == "train", sensors]
    forest = IsolationForest(
        n_estimators=200, contamination=IFOREST_SHARE, random_state=42, n_jobs=-1
    ).fit(train)

    # decision_function is below 0 for anomalies; flip it so higher is odder.
    scored = readings[KEYS].assign(
        sensor="all", score=-forest.decision_function(readings[sensors])
    )
    return scored[scored["score"] > 0].assign(method="iforest")


def mark_agreement(anomalies):
    """Add both_methods: did the two methods flag the same engine and cycle?"""
    methods = anomalies.groupby(KEYS)["method"].transform("nunique")
    return anomalies.assign(both_methods=methods == 2)


def detect_anomalies(readings):
    """Run both methods and return one table of flags."""
    sensors = sensor_columns(readings)
    flags = pd.concat(
        [
            find_zscore_anomalies(readings, sensors),
            find_iforest_anomalies(readings, sensors),
        ],
        ignore_index=True,
    )
    return mark_agreement(flags[OUTPUT_COLUMNS])


def save_anomalies(anomalies, db):
    """Replace all anomaly rows in one transaction."""
    with db.begin() as connection:
        create_tables(connection)
        connection.execute(text("DELETE FROM anomalies"))
        anomalies.to_sql(
            "anomalies", connection, if_exists="append", index=False, chunksize=5000
        )


def summarise(anomalies, readings):
    """Compare flag rates near failure and earlier, on training engines."""
    train = readings[readings["split"] == "train"]
    flagged = anomalies[anomalies["split"] == "train"]
    near_failure = train["rul_label"] < 30

    lines = []
    for name, rows in [
        ("zscore", flagged[flagged["method"] == "zscore"]),
        ("iforest", flagged[flagged["method"] == "iforest"]),
        ("both", flagged[flagged["both_methods"]]),
    ]:
        cycles = pd.MultiIndex.from_frame(rows[["engine_id", "cycle"]])
        hit = pd.MultiIndex.from_frame(train[["engine_id", "cycle"]]).isin(cycles)
        lines.append(
            f"{name}: {hit.sum()} train cycles flagged; "
            f"{hit[near_failure].mean():.1%} of the last 30 cycles, "
            f"{hit[~near_failure].mean():.1%} of earlier ones"
        )
    return "\n".join(lines)


def main():
    db = get_db()
    readings = read_readings(db)
    anomalies = detect_anomalies(readings)
    save_anomalies(anomalies, db)
    print(f"Saved {len(anomalies)} anomaly rows.")
    print(summarise(anomalies, readings))


if __name__ == "__main__":
    main()
