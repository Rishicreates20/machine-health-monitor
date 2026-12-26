import numpy as np
import pandas as pd

from models.forecast import (
    backtest,
    forecast_engines,
    forecast_series,
    pick_trending_sensors,
    save_forecasts,
)


def test_picks_the_sensor_that_wears(readings):
    assert pick_trending_sensors(readings, count=1) == ["sensor_4"]


def test_forecast_follows_a_steady_trend():
    noise = np.random.default_rng(1).normal(0, 0.1, 80)
    result = forecast_series(np.arange(80) + noise, horizon=20)

    assert len(result) == 20
    assert abs(result["forecast"].iloc[-1] - 99) < 2
    assert (result["lower"] < result["forecast"]).all()
    assert (result["forecast"] < result["upper"]).all()


def test_forecast_covers_the_20_cycles_after_the_last_one(readings):
    test = readings[readings["split"] == "test"]
    result = forecast_engines(test, ["sensor_4"])

    assert len(result) == 40
    assert result.groupby("engine_id")["cycle"].agg(["min", "max"]).to_numpy().tolist() == [
        [41, 60],
        [41, 60],
    ]


def test_backtest_beats_the_naive_forecast_on_a_clear_trend(readings):
    result = backtest(readings, ["sensor_4"]).loc["sensor_4"]

    assert result["model_rmse"] < result["naive_rmse"]


def test_saving_twice_does_not_duplicate_rows(readings, db):
    result = forecast_engines(readings[readings["split"] == "test"], ["sensor_4"])
    save_forecasts(result, db)
    save_forecasts(result, db)

    assert len(pd.read_sql("SELECT * FROM sensor_forecasts", db)) == 40
