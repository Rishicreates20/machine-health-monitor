"""Side experiment: does capping the RUL label at 125 help?

Not part of the pipeline. It trains with and without the cap and compares the
errors on held-out TRAINING engines, for cycles close enough to failure to
matter. Run it with: python -m models.cap_experiment
"""

import pandas as pd
from sklearn.metrics import root_mean_squared_error
from sklearn.model_selection import GroupKFold, cross_val_predict

from etl.load import get_db
from models.data import read_readings
from models.rul_model import FOLDS, RUL_CAP, build_features, candidates, cap_rul

MODELS = [
    ("Linear Regression", "default"),
    ("XGBoost", "max_depth=5, n_estimators=400"),
]


def main():
    readings = read_readings(get_db())
    train = readings[readings["split"] == "train"].reset_index(drop=True)
    features = build_features(train)
    true_rul = train["rul_label"].astype(float)

    rows = []
    for name, label in [("no cap", true_rul), ("cap 125", cap_rul(true_rul))]:
        for key in MODELS:
            predicted = cross_val_predict(
                candidates()[key],
                features,
                label,
                groups=train["engine_id"],
                cv=GroupKFold(FOLDS),
            ).clip(0)
            row = {"model": key[0], "label": name}
            for limit in (50, RUL_CAP):
                close = true_rul <= limit
                row[f"rmse_last_{limit}_cycles"] = root_mean_squared_error(
                    true_rul[close], predicted[close]
                )
            rows.append(row)
    print(pd.DataFrame(rows).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
