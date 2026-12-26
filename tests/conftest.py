import os

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from etl.load import create_tables

TABLES = [
    "engine_readings", "test_rul", "anomalies", "sensor_forecasts",
    "rul_predictions", "model_metrics",
]


@pytest.fixture
def db():
    """An empty test database. These tests delete rows, so they never use
    DATABASE_URL: they need TEST_DATABASE_URL, and are skipped without it."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to run the database tests")
    engine = create_engine(url)
    if not engine.url.database.endswith("_test"):
        pytest.fail("TEST_DATABASE_URL must name a database that ends in _test")
    with engine.begin() as connection:
        create_tables(connection)
        connection.execute(text(f"TRUNCATE {', '.join(TABLES)}"))
    yield engine
    engine.dispose()


@pytest.fixture
def readings():
    """Small made-up fleet: sensor 4 climbs with wear, sensor 9 is only noise."""
    random = np.random.default_rng(0)
    parts = []
    for split, engines, length in [("train", 6, 60), ("test", 2, 40)]:
        for engine_id in range(1, engines + 1):
            cycle = np.arange(1, length + 1)
            parts.append(
                pd.DataFrame(
                    {
                        "split": split,
                        "engine_id": engine_id,
                        "cycle": cycle,
                        "sensor_4": 100 + cycle / 10 + random.normal(0, 0.2, length),
                        "sensor_9": 50 + random.normal(0, 1, length),
                        "rul_label": length - cycle if split == "train" else np.nan,
                    }
                )
            )
    return pd.concat(parts, ignore_index=True)
