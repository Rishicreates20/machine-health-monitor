"""RUL model: predict how many cycles each test engine has left.

Run it with: python -m models.rul_model
"""

from datetime import date

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text
from xgboost import XGBRegressor

from etl.load import create_tables, get_db
from models.data import read_readings, sensor_columns

RUL_CAP = 125
WINDOWS = (5, 20)
FOLDS = 5


def build_features(readings):
    """Rolling mean and standard deviation of every sensor, per engine.

    A rolling window only looks back, so a row never sees its own future.
    Early rows use the cycles they have; one single cycle has a deviation of 0.
    """
    sensors = sensor_columns(readings)
    engines = readings.groupby(["split", "engine_id"], sort=False)[sensors]
    parts = []
    for window in WINDOWS:
        rolling = engines.rolling(window, min_periods=1)
        mean = rolling.mean().droplevel([0, 1])
        std = rolling.std().droplevel([0, 1]).fillna(0)
        parts += [mean.add_suffix(f"_mean_{window}"), std.add_suffix(f"_std_{window}")]
    return pd.concat(parts, axis=1).loc[readings.index]


def cap_rul(rul, cap=RUL_CAP):
    """Limit the label: a healthy engine shows no wear, so 300 looks like 125."""
    return rul.clip(upper=cap)


def risk_band(predicted_rul):
    """Turn predicted cycles left into the band shown on the dashboard."""
    if predicted_rul < 30:
        return "Critical"
    if predicted_rul <= 75:
        return "Warning"
    return "Healthy"


def candidates():
    """Every model and setting to compare. Keep this small and explainable."""
    options = {
        ("Linear Regression", "default"): make_pipeline(
            StandardScaler(), LinearRegression()
        )
    }
    for leaf in (5, 20, 50):
        options["Random Forest", f"min_samples_leaf={leaf}"] = RandomForestRegressor(
            n_estimators=150,
            min_samples_leaf=leaf,
            max_features=0.33,
            random_state=42,
            n_jobs=-1,
        )
    for depth in (3, 5):
        for trees in (150, 400):
            options["XGBoost", f"max_depth={depth}, n_estimators={trees}"] = (
                XGBRegressor(
                    max_depth=depth,
                    n_estimators=trees,
                    learning_rate=0.05,
                    subsample=0.8,
                    colsample_bytree=0.5,
                    random_state=42,
                    n_jobs=-1,
                )
            )
    return options


def cross_validate(features, label, engine_ids):
    """Score every candidate on training engines it has not seen.

    GroupKFold keeps all cycles of an engine in one fold. A plain random split
    would put neighbouring cycles of one engine on both sides, which is leakage.
    """
    rows = []
    for (model, settings), estimator in candidates().items():
        predicted = cross_val_predict(
            estimator, features, label, groups=engine_ids, cv=GroupKFold(FOLDS)
        )
        rmse = root_mean_squared_error(label, predicted.clip(0, RUL_CAP))
        rows.append({"model": model, "settings": settings, "validation_rmse": rmse})
    return pd.DataFrame(rows)


def train_and_predict(readings):
    """Choose settings on training engines, then predict the test engines.

    Returns (predictions, metrics). The true test RUL is not used here at all.
    """
    readings = readings.reset_index(drop=True)
    features = build_features(readings)
    is_train = readings["split"] == "train"
    train_features = features[is_train]
    label = cap_rul(readings.loc[is_train, "rul_label"].astype(float))

    scores = cross_validate(train_features, label, readings.loc[is_train, "engine_id"])
    best = scores.loc[scores.groupby("model")["validation_rmse"].idxmin()]
    # The dashboard follows the model that won on validation, not on test.
    metrics = best.assign(
        is_selected=best["validation_rmse"] == best["validation_rmse"].min()
    ).reset_index(drop=True)

    # Each test engine gets one prediction, from its last known cycle.
    last_rows = readings[~is_train].groupby("engine_id")["cycle"].idxmax()
    options = candidates()
    parts = []
    for row in metrics.itertuples():
        estimator = options[row.model, row.settings].fit(train_features, label)
        predicted = estimator.predict(features.loc[last_rows]).clip(0, RUL_CAP)
        parts.append(
            pd.DataFrame(
                {
                    "engine_id": last_rows.index,
                    "predicted_rul": np.asarray(predicted, dtype=float),
                    "model": row.model,
                }
            )
        )
    predictions = pd.concat(parts, ignore_index=True)
    predictions["risk_band"] = predictions["predicted_rul"].map(risk_band)
    return predictions, metrics


def score_on_test(predictions, metrics, true_rul):
    """Add the true RUL and the test scores. This is the only use of the answers."""
    predictions = predictions.merge(true_rul, on="engine_id", validate="many_to_one")
    scores = [
        {
            "model": model,
            "test_rmse": root_mean_squared_error(rows["true_rul"], rows["predicted_rul"]),
            "test_mae": mean_absolute_error(rows["true_rul"], rows["predicted_rul"]),
        }
        for model, rows in predictions.groupby("model")
    ]
    return predictions, metrics.merge(pd.DataFrame(scores), on="model")


def save_predictions(predictions, metrics, db, run_date):
    """Replace this date's rows, so a second run on one day adds no duplicates."""
    with db.begin() as connection:
        create_tables(connection)
        for table, rows in [
            ("rul_predictions", predictions),
            ("model_metrics", metrics),
        ]:
            connection.execute(
                text(f"DELETE FROM {table} WHERE run_date = :run_date"),
                {"run_date": run_date},
            )
            rows.assign(run_date=run_date).to_sql(
                table, connection, if_exists="append", index=False
            )


def main(run_date=None):
    db = get_db()
    predictions, metrics = train_and_predict(read_readings(db))
    true_rul = pd.read_sql("SELECT engine_id, true_rul FROM test_rul", db)
    predictions, metrics = score_on_test(predictions, metrics, true_rul)
    save_predictions(predictions, metrics, db, run_date or date.today())

    print(metrics.sort_values("validation_rmse").round(2).to_string(index=False))
    selected = metrics.loc[metrics["is_selected"], "model"].item()
    bands = predictions.loc[predictions["model"] == selected, "risk_band"]
    print(f"{selected} risk bands: {bands.value_counts().to_dict()}")


if __name__ == "__main__":
    main()
