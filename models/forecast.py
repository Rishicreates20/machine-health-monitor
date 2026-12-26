"""Forecasting: project the clearest wear sensors 20 cycles ahead.

Run it with: python -m models.forecast
"""

import warnings

import numpy as np
import pandas as pd
from sqlalchemy import text
from statsmodels.tools.sm_exceptions import ConvergenceWarning
from statsmodels.tsa.exponential_smoothing.ets import ETSModel

from etl.load import create_tables, get_db
from models.data import read_readings, sensor_columns

HORIZON = 20  # cycles to forecast
SENSOR_COUNT = 3
INTERVAL = 0.95


def pick_trending_sensors(readings, count=SENSOR_COUNT):
    """Pick the sensors that move most steadily as training engines wear out.

    Correlating ranks (Spearman correlation) asks "does it keep going one way?"
    and does not need the path to be a straight line. It is averaged over engines.
    """
    train = readings[readings["split"] == "train"]
    sensors = sensor_columns(readings)
    per_engine = [
        engine[sensors].rank().corrwith(engine["cycle"].rank())
        for _, engine in train.groupby("engine_id")
    ]
    # A sensor that never moves in one engine has no correlation: count it as 0.
    strength = pd.DataFrame(per_engine).fillna(0).mean().abs()
    return strength.nlargest(count).index.tolist()


def forecast_series(values, horizon=HORIZON):
    """Forecast one sensor of one engine with exponential smoothing.

    The model has a level and a trend (Holt's method). ETSModel is the
    Statsmodels version that also gives prediction intervals.
    """
    values = pd.Series(np.asarray(values, dtype=float))
    # Fit on numbers with mean 0 and spread 1. Sensor 4 is near 1400 and sensor
    # 11 near 47, and the optimiser works better when the scale is always alike.
    centre, spread = values.mean(), values.std(ddof=0)
    if spread == 0:
        raise ValueError("Cannot forecast a sensor that never changes")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        fit = ETSModel((values - centre) / spread, error="add", trend="add").fit(
            disp=False
        )
    prediction = fit.get_prediction(
        start=len(values), end=len(values) + horizon - 1
    ).summary_frame(alpha=1 - INTERVAL)
    return pd.DataFrame(
        {
            "forecast": prediction["mean"].to_numpy() * spread + centre,
            "lower": prediction["pi_lower"].to_numpy() * spread + centre,
            "upper": prediction["pi_upper"].to_numpy() * spread + centre,
        }
    )


def forecast_engines(readings, sensors, horizon=HORIZON):
    """Forecast every sensor of every engine in `readings`."""
    parts = []
    for (split, engine_id), engine in readings.groupby(["split", "engine_id"]):
        last_cycle = engine["cycle"].max()
        for sensor in sensors:
            parts.append(
                forecast_series(engine[sensor], horizon).assign(
                    split=split,
                    engine_id=engine_id,
                    sensor=sensor,
                    cycle=range(last_cycle + 1, last_cycle + horizon + 1),
                )
            )
    return pd.concat(parts, ignore_index=True)


def backtest(readings, sensors, horizon=HORIZON):
    """Hide the last cycles of the training engines, forecast them and compare.

    The naive forecast repeats the average of the last 5 visible readings. If
    exponential smoothing cannot beat that, it is not worth its complexity.
    """
    train = readings[readings["split"] == "train"]
    cycles_left = train.groupby("engine_id")["cycle"].transform("max") - train["cycle"]
    visible, hidden = train[cycles_left >= horizon], train[cycles_left < horizon]

    predicted = forecast_engines(visible, sensors, horizon)
    actual = hidden.melt(
        id_vars=["engine_id", "cycle"],
        value_vars=sensors,
        var_name="sensor",
        value_name="actual",
    )
    naive = (
        visible.groupby("engine_id")[sensors]
        .apply(lambda engine: engine.tail(5).mean())
        .rename_axis(columns="sensor")
        .stack()
        .rename("naive")
        .reset_index()
    )
    both = predicted.merge(actual, on=["engine_id", "cycle", "sensor"]).merge(
        naive, on=["engine_id", "sensor"]
    )
    both["model_error"] = (both["forecast"] - both["actual"]) ** 2
    both["naive_error"] = (both["naive"] - both["actual"]) ** 2
    both["inside"] = both["actual"].between(both["lower"], both["upper"])

    result = both.groupby("sensor")[["model_error", "naive_error", "inside"]].mean()
    return pd.DataFrame(
        {
            "model_rmse": result["model_error"] ** 0.5,
            "naive_rmse": result["naive_error"] ** 0.5,
            "interval_coverage": result["inside"],
        }
    )


def save_forecasts(forecasts, db):
    """Replace all forecast rows in one transaction."""
    with db.begin() as connection:
        create_tables(connection)
        connection.execute(text("DELETE FROM sensor_forecasts"))
        forecasts.to_sql(
            "sensor_forecasts",
            connection,
            if_exists="append",
            index=False,
            chunksize=5000,
        )


def main():
    db = get_db()
    readings = read_readings(db)
    sensors = pick_trending_sensors(readings)
    print(f"Clearest wear sensors: {', '.join(sensors)}")

    # Only test engines are still "flying". Training engines have already
    # failed, so there is nothing after their last cycle to forecast.
    forecasts = forecast_engines(readings[readings["split"] == "test"], sensors)
    save_forecasts(forecasts, db)
    print(f"Saved {len(forecasts)} forecast rows.")

    print("Backtest on the last 20 cycles of the training engines:")
    print(backtest(readings, sensors).round(3).to_string())


if __name__ == "__main__":
    main()
