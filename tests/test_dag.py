"""Checks the DAG itself. Runs inside the Airflow image; skipped elsewhere."""

from pathlib import Path

import pytest

pytest.importorskip("airflow")

DAG_FILE = Path(__file__).resolve().parent.parent / "dags" / "machine_health_dag.py"


def test_dag_runs_the_stages_in_order():
    import runpy

    dag = runpy.run_path(str(DAG_FILE))["machine_health"]()

    order = [
        "extract", "transform", "load", "detect_anomalies", "forecast", "predict_rul",
    ]
    assert sorted(dag.task_ids) == sorted(order)
    for before, after in zip(order, order[1:], strict=False):
        assert dag.get_task(before).downstream_task_ids == {after}
    assert dag.schedule == "@daily"
    assert dag.catchup is False
