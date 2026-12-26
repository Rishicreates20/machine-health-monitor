"""The daily Machine Health pipeline.

Each task calls the same plain Python functions you can run by hand. Tasks run
as separate processes, so the ETL steps hand their tables over as CSV files in
a staging folder; only small values belong in Airflow's own database.

The project imports sit inside the tasks because Airflow re-reads this file
all the time, and importing the model libraries on every read would be slow.
"""

import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from airflow.sdk import dag, task

RAW_DIR = Path(os.environ.get("RAW_DIR", "/opt/airflow/data/raw"))
STAGING_DIR = Path(os.environ.get("STAGING_DIR", "/opt/airflow/staging"))


@dag(
    dag_id="machine_health",
    description="FD001 ETL, anomaly flags, sensor forecasts and RUL predictions",
    schedule="@daily",
    start_date=datetime(2026, 12, 24),
    catchup=False,  # the source files are the whole history, nothing to backfill
    max_active_runs=1,  # two runs would overwrite each other's staging files
    default_args={"retries": 1, "retry_delay": timedelta(minutes=1)},
    tags=["machine-health"],
)
def machine_health():
    @task
    def extract():
        """Copy the raw files to staging, so the run works on a fixed copy."""
        from etl.extract import extract as read_raw

        STAGING_DIR.mkdir(parents=True, exist_ok=True)
        for name in ("train_FD001.txt", "test_FD001.txt", "RUL_FD001.txt"):
            shutil.copyfile(RAW_DIR / name, STAGING_DIR / name)
        train, test, true_rul = read_raw(STAGING_DIR)
        print(f"Read {len(train)} train, {len(test)} test, {len(true_rul)} RUL rows")

    @task
    def transform():
        from etl.extract import extract as read_raw
        from etl.transform import transform as clean

        readings, true_rul = clean(*read_raw(STAGING_DIR))
        readings.to_csv(STAGING_DIR / "readings.csv", index=False)
        true_rul.to_csv(STAGING_DIR / "true_rul.csv", index=False)

    @task
    def load():
        import pandas as pd

        from etl.load import get_db
        from etl.load import load as write

        # round_trip reads back exactly the decimals that were written, and
        # Int64 keeps rul_label whole although test rows have none.
        readings = pd.read_csv(
            STAGING_DIR / "readings.csv",
            dtype={"rul_label": "Int64"},
            float_precision="round_trip",
        )
        true_rul = pd.read_csv(STAGING_DIR / "true_rul.csv")
        write(readings, true_rul, get_db())
        print(f"Loaded {len(readings)} readings and {len(true_rul)} true RUL values")

    @task
    def detect_anomalies():
        from models.anomaly import main

        main()

    @task
    def forecast():
        from models.forecast import main

        main()

    @task
    def predict_rul(dag_run=None):
        from models.rul_model import main

        # The run's own date, so a retry after midnight replaces the same rows.
        main(run_date=dag_run.run_after.date())

    (
        extract()
        >> transform()
        >> load()
        >> detect_anomalies()
        >> forecast()
        >> predict_rul()
    )


machine_health()
