from datetime import date

import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LinearRegression

from models import rul_model
from models.rul_model import (
    build_features,
    cap_rul,
    risk_band,
    save_predictions,
    score_on_test,
    train_and_predict,
)


@pytest.fixture
def quick_candidates(monkeypatch):
    """Two fast models, so the tests do not train hundreds of trees."""
    monkeypatch.setattr(
        rul_model,
        "candidates",
        lambda: {
            ("Linear Regression", "default"): LinearRegression(),
            ("No intercept", "default"): LinearRegression(fit_intercept=False),
        },
    )


def test_features_match_a_hand_calculation():
    readings = pd.DataFrame(
        {
            "split": "train",
            "engine_id": [1] * 6 + [2],
            "cycle": [1, 2, 3, 4, 5, 6, 1],
            "sensor_4": [1.0, 2, 3, 4, 5, 6, 100],
        }
    )
    features = build_features(readings)

    assert features["sensor_4_mean_5"].tolist() == [1, 1.5, 2, 2.5, 3, 4, 100]
    assert features["sensor_4_mean_20"].iloc[5] == 3.5
    assert features["sensor_4_std_5"].iloc[5] == pytest.approx(np.std([2, 3, 4, 5, 6], ddof=1))
    assert features["sensor_4_std_5"].iloc[6] == 0


def test_features_never_look_ahead(readings):
    whole = build_features(readings)
    past = readings[readings["cycle"] <= 25]

    pd.testing.assert_frame_equal(whole.loc[past.index], build_features(past))


def test_cap_limits_only_the_long_lives():
    assert cap_rul(pd.Series([300, 125, 10])).tolist() == [125, 125, 10]


@pytest.mark.parametrize(
    ("rul", "band"),
    [(0, "Critical"), (29.9, "Critical"), (30, "Warning"), (75, "Warning"), (75.1, "Healthy")],
)
def test_risk_band_edges(rul, band):
    assert risk_band(rul) == band


def test_cross_validation_never_splits_an_engine(readings, monkeypatch):
    seen = []

    class Spy(LinearRegression):
        def fit(self, features, label):
            seen.append(set(features.index))
            return super().fit(features, label)

    monkeypatch.setattr(rul_model, "candidates", lambda: {("Spy", "default"): Spy()})
    train = readings[readings["split"] == "train"]
    rul_model.cross_validate(
        build_features(train), train["rul_label"], train["engine_id"]
    )

    assert len(seen) == rul_model.FOLDS
    for fold in seen:
        for _, rows in train.groupby("engine_id"):
            assert len(fold & set(rows.index)) in (0, len(rows))


def test_one_prediction_per_test_engine_and_model(readings, quick_candidates):
    predictions, metrics = train_and_predict(readings)

    assert sorted(predictions["engine_id"]) == [1, 1, 2, 2]
    assert predictions["predicted_rul"].between(0, 125).all()
    # Both test engines stop at cycle 40 of a 60-cycle life.
    linear = predictions[predictions["model"] == "Linear Regression"]
    assert linear["predicted_rul"].sub(20).abs().max() < 10
    assert metrics["is_selected"].sum() == 1


def test_same_day_rerun_replaces_and_new_day_adds(readings, quick_candidates, db):
    true_rul = pd.DataFrame({"engine_id": [1, 2], "true_rul": [20, 20]})
    predictions, metrics = score_on_test(*train_and_predict(readings), true_rul)

    save_predictions(predictions, metrics, db, date(2026, 12, 28))
    save_predictions(predictions, metrics, db, date(2026, 12, 28))
    assert len(pd.read_sql("SELECT * FROM rul_predictions", db)) == 4

    save_predictions(predictions, metrics, db, date(2026, 12, 29))
    assert len(pd.read_sql("SELECT * FROM rul_predictions", db)) == 8
    # Power BI's view shows only the newest day.
    assert len(pd.read_sql("SELECT * FROM latest_predictions", db)) == 4
