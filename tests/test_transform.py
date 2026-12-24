import pandas as pd
import pytest

from etl.transform import (
    add_rul_label,
    find_flat_sensors,
    name_columns,
    transform,
)


def make_raw(engine_lengths, flat_sensors=(1, 5)):
    """Build a small raw table, e.g. {1: 3} is engine 1 with 3 cycles."""
    rows = []
    for engine_id, length in engine_lengths.items():
        for cycle in range(1, length + 1):
            sensors = [
                100.0 if number in flat_sensors else number + engine_id + cycle / 10
                for number in range(1, 22)
            ]
            rows.append([engine_id, cycle, 0.1, 0.2, 100.0] + sensors)
    return pd.DataFrame(rows)


def test_name_columns_names_all_26_in_order():
    named = name_columns(make_raw({1: 2}))

    assert len(named.columns) == 26
    assert list(named.columns[:6]) == [
        "engine_id", "cycle", "settings_1", "settings_2", "settings_3", "sensor_1",
    ]
    assert named.columns[-1] == "sensor_21"


def test_name_columns_rejects_a_file_with_missing_columns():
    with pytest.raises(ValueError, match="Expected 26 columns, got 25"):
        name_columns(make_raw({1: 2}).drop(columns=25))


def test_find_flat_sensors_returns_only_sensors_that_never_change():
    train = name_columns(make_raw({1: 3, 2: 3}, flat_sensors=(1, 5)))

    assert find_flat_sensors(train) == ["sensor_1", "sensor_5"]


def test_rul_label_counts_down_to_zero_for_each_engine():
    train = pd.DataFrame({"engine_id": [1, 1, 1, 2, 2], "cycle": [1, 2, 3, 1, 2]})

    assert add_rul_label(train)["rul_label"].tolist() == [2, 1, 0, 1, 0]


def test_flat_sensors_are_chosen_from_train_not_test():
    # Sensor 7 is flat in test only, so it must stay. Sensor 5 is flat in
    # train only, so it must be dropped from both.
    readings, _ = transform(
        make_raw({1: 3}, flat_sensors=(5,)),
        make_raw({1: 2}, flat_sensors=(7,)),
        pd.DataFrame([40]),
    )

    assert "sensor_7" in readings.columns
    assert "sensor_5" not in readings.columns


def test_transform_keeps_every_row_and_labels_only_train():
    readings, _ = transform(
        make_raw({1: 3, 2: 4}), make_raw({1: 2, 2: 1}), pd.DataFrame([40, 50])
    )
    train = readings[readings["split"] == "train"]
    test = readings[readings["split"] == "test"]

    assert len(train) == 7
    assert len(test) == 3
    assert train["rul_label"].notna().all()
    assert test["rul_label"].isna().all()


def test_true_rul_lines_are_matched_to_engine_ids():
    _, true_rul = transform(
        make_raw({1: 3}), make_raw({1: 2, 2: 2}), pd.DataFrame([40, 50])
    )

    assert true_rul.to_dict("list") == {"engine_id": [1, 2], "true_rul": [40, 50]}


def test_transform_rejects_a_rul_file_of_the_wrong_length():
    with pytest.raises(ValueError, match="same engines"):
        transform(make_raw({1: 3}), make_raw({1: 2, 2: 2}), pd.DataFrame([40]))
