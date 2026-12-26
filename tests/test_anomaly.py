import pandas as pd

from models.anomaly import (
    detect_anomalies,
    find_zscore_anomalies,
    mark_agreement,
    rolling_z_scores,
    save_anomalies,
)


def test_zscore_flags_a_spike_at_the_right_place(readings):
    spike = (readings["split"] == "test") & (readings["engine_id"] == 2) & (
        readings["cycle"] == 30
    )
    readings.loc[spike, "sensor_9"] += 100

    flags = find_zscore_anomalies(readings, ["sensor_9"])
    worst = flags.loc[flags["score"].idxmax()]

    assert (worst["split"], worst["engine_id"], worst["cycle"]) == ("test", 2, 30)


def test_zscore_of_a_reading_ignores_later_readings(readings):
    engine = readings[(readings["split"] == "test") & (readings["engine_id"] == 1)]

    whole = rolling_z_scores(engine, ["sensor_4"])
    cut = rolling_z_scores(engine[engine["cycle"] <= 30], ["sensor_4"])

    pd.testing.assert_series_equal(whole["sensor_4"].head(30), cut["sensor_4"])


def test_zscore_starts_fresh_for_each_engine(readings):
    scores = rolling_z_scores(readings, ["sensor_4"])

    assert scores.loc[scores["cycle"] <= 20, "sensor_4"].isna().all()
    assert scores.loc[scores["cycle"] > 20, "sensor_4"].notna().all()


def test_zscore_skips_a_sensor_that_did_not_move(readings):
    readings["sensor_6"] = 21.61
    readings.loc[readings["cycle"] == 30, "sensor_6"] = 21.60

    flags = find_zscore_anomalies(readings, ["sensor_6"])

    assert 30 not in set(flags["cycle"])


def test_agreement_needs_both_methods_on_the_same_cycle():
    flags = pd.DataFrame(
        {
            "split": "test",
            "engine_id": 1,
            "cycle": [30, 30, 30, 31, 31],
            "sensor": ["sensor_4", "sensor_9", "all", "sensor_4", "sensor_9"],
            "method": ["zscore", "zscore", "iforest", "zscore", "zscore"],
        }
    )

    assert mark_agreement(flags)["both_methods"].tolist() == [True] * 3 + [False] * 2


def test_saving_twice_does_not_duplicate_rows(readings, db):
    anomalies = detect_anomalies(readings)
    save_anomalies(anomalies, db)
    save_anomalies(anomalies, db)

    assert len(pd.read_sql("SELECT * FROM anomalies", db)) == len(anomalies) > 0
