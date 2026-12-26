"""Run every stage once, without Airflow: python run_pipeline.py"""

from etl import run as etl
from models import anomaly, forecast, rul_model


def main():
    for name, stage in [
        ("ETL", etl),
        ("Anomaly detection", anomaly),
        ("Forecasting", forecast),
        ("RUL model (takes a minute or two)", rul_model),
    ]:
        print(f"\n== {name} ==", flush=True)
        stage.main()


if __name__ == "__main__":
    main()
