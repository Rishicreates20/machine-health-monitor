"""Shared helpers for the models: read the readings and sort out the columns."""

import pandas as pd


def read_readings(db):
    """Read every engine reading, in time order for each engine."""
    return pd.read_sql(
        "SELECT * FROM engine_readings ORDER BY split, engine_id, cycle", db
    )


def sensor_columns(readings):
    """List the sensors that survived the flat-sensor check in the ETL."""
    return [column for column in readings.columns if column.startswith("sensor_")]
