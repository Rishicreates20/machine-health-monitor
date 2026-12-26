import pandas as pd
import pytest
from sqlalchemy import text

from etl.load import load
from etl.transform import transform
from tests.test_transform import make_raw


def count(db, table):
    with db.connect() as connection:
        return connection.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()


def small_dataset():
    flat = (1, 5, 10, 16, 18, 19)
    return transform(
        make_raw({1: 5, 2: 4}, flat), make_raw({1: 3}, flat), pd.DataFrame([40])
    )


def test_loading_twice_does_not_duplicate_rows(db):
    readings, true_rul = small_dataset()

    load(readings, true_rul, db)
    load(readings, true_rul, db)

    assert count(db, "engine_readings") == 12
    assert count(db, "test_rul") == 1


def test_a_failed_load_keeps_the_previous_data(db):
    readings, true_rul = small_dataset()
    load(readings, true_rul, db)

    # A repeated engine breaks the test_rul primary key AFTER the old rows were
    # deleted and the new readings inserted. All of that must be undone.
    with pytest.raises(Exception, match="duplicate key"):
        load(readings.head(2), pd.concat([true_rul, true_rul]), db)

    assert count(db, "engine_readings") == 12
    assert count(db, "test_rul") == 1
