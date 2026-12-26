"""Transform: name the columns, drop flat sensors and add the RUL label.

These functions only take and return DataFrames. They never touch files or the
database, which is what makes them easy to test.
"""

import pandas as pd

SETTING_COLUMNS = [f"settings_{i}" for i in range(1, 4)]
SENSOR_COLUMNS = [f"sensor_{i}" for i in range(1, 22)]
COLUMNS = ["engine_id", "cycle"] + SETTING_COLUMNS + SENSOR_COLUMNS


def name_columns(raw):
    """Give the 26 unnamed columns their names."""
    if raw.shape[1] != len(COLUMNS):
        raise ValueError(f"Expected {len(COLUMNS)} columns, got {raw.shape[1]}")
    return raw.set_axis(COLUMNS, axis=1)


def find_flat_sensors(train):
    """List the sensors that hold one single value in the whole training set."""
    return [sensor for sensor in SENSOR_COLUMNS if train[sensor].nunique() == 1]


def add_rul_label(train):
    """Add cycles left before failure: the engine's last cycle minus this one.

    This works for training engines only, because they run until they fail.
    """
    last_cycle = train.groupby("engine_id")["cycle"].transform("max")
    return train.assign(rul_label=last_cycle - train["cycle"])


def transform_true_rul(raw_true_rul):
    """Turn RUL_FD001.txt into a table: line 1 is engine 1, line 2 is engine 2..."""
    return pd.DataFrame(
        {
            "engine_id": range(1, len(raw_true_rul) + 1),
            "true_rul": raw_true_rul.iloc[:, 0],
        }
    )


def transform(raw_train, raw_test, raw_true_rul):
    """Return (readings, true_rul), ready to load."""
    train = name_columns(raw_train)
    test = name_columns(raw_test)

    # Choose the flat sensors from train only, then drop the same ones from
    # test. Letting test data influence the choice would be leakage.
    flat_sensors = find_flat_sensors(train)
    train = train.drop(columns=flat_sensors)
    test = test.drop(columns=flat_sensors)

    train = add_rul_label(train).assign(split="train")
    # Test engines stop before failing, so their rows get no label.
    test = test.assign(split="test")

    readings = pd.concat([train, test], ignore_index=True)
    # The test rows have no label, which turned the column into decimals.
    # "Int64" is the pandas whole-number type that allows missing values.
    readings["rul_label"] = readings["rul_label"].astype("Int64")

    true_rul = transform_true_rul(raw_true_rul)
    if set(true_rul["engine_id"]) != set(test["engine_id"]):
        raise ValueError("RUL file and test file do not cover the same engines")

    return readings, true_rul
