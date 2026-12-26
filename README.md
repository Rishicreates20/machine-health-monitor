# Machine Health Monitor

[![Tests](https://github.com/Rishicreates20/machine-health-monitor/actions/workflows/tests.yml/badge.svg)](https://github.com/Rishicreates20/machine-health-monitor/actions/workflows/tests.yml)

A predictive maintenance pipeline for jet engines. Every day it loads NASA's
C-MAPSS sensor data into PostgreSQL, flags unusual readings, forecasts the
sensors that show wear, and predicts how many flight cycles each engine has
left before it fails. A Power BI report shows the result.

```mermaid
flowchart LR
    raw["NASA text files<br/>FD001"] --> etl["Python ETL<br/>extract, transform, load"]
    etl --> db[("PostgreSQL 16")]
    db <--> models["Models<br/>anomalies, forecasts, RUL"]
    db --> bi["Power BI<br/>3 pages"]
    airflow["Airflow, daily"] -.runs.-> etl
    airflow -.runs.-> models
```

## Results

All numbers come from a run on the real FD001 files: 20,631 training readings
and 13,096 test readings, from 100 engines each.

### Cycles left before failure (RUL)

| Model | Validation RMSE | Test RMSE | Test MAE |
| :--- | ---: | ---: | ---: |
| **XGBoost** (selected) | **16.85** | **18.56** | 13.91 |
| Random Forest | 17.90 | 19.12 | 14.03 |
| Linear Regression (baseline) | 18.12 | 19.05 | 15.19 |

![Test RMSE per model, and predicted against true cycles left](docs/images/model-results.png)

- XGBoost won on validation, so the dashboard uses it. On the 100 test engines
  its lead over plain linear regression is only 0.5 cycles, which is too small
  to call a real difference.
- XGBoost's numbers depend slightly on the machine: the same code and library
  version scored 18.84 on Linux and 18.56 on Windows. The table is the Windows
  run. The other two models scored the same on both.
- 25 test engines truly had fewer than 30 cycles left. XGBoost rated 18 of them
  Critical and the other 7 Warning. It rated none of them Healthy.
- Validation RMSE covers every cycle of held-out training engines, against the
  capped label. Test RMSE covers one prediction per engine, against the true
  value without a cap. The two columns are not directly comparable.

**Why the label is capped at 125 cycles.** A healthy engine's sensors look the
same at 300 cycles left as at 150, so there is nothing to learn from the
difference. Capping cut the error on held-out training engines in their last
50 cycles from 17.1 to 14.5 for XGBoost, and from 24.7 to 18.1 for linear
regression (`python -m models.cap_experiment`).

### Anomalies

| Method | Flagged in the last 30 cycles | Flagged earlier |
| :--- | ---: | ---: |
| Rolling z-score, any sensor | 21.4% of cycles | 11.6% of cycles |
| Isolation Forest, all sensors together | 6.7% | 0.0% |
| Both on the same cycle | 2.7% | 0.0% |

(Training engines, where the failure date is known.) Z-scores find single
spikes and are easy to explain, but with 15 sensors per cycle many flags are
just noise. The Isolation Forest flags far less, and almost only near failure.

### Forecasts

Exponential smoothing with a trend, 20 cycles ahead, on the three sensors that
drift most steadily with age. To test it, the last 20 cycles of every training
engine were hidden and then forecast:

| Sensor | Forecast RMSE | RMSE of repeating the recent average | Readings inside the 95% interval |
| :--- | ---: | ---: | ---: |
| 4 | 5.997 | 7.426 | 83.5% |
| 11 | 0.159 | 0.222 | 81.2% |
| 12 | 0.454 | 0.588 | 82.7% |

The forecast beats the simple alternative, but its intervals are too narrow:
they should hold 95% of the readings and hold about 82%. The last cycles before
failure are the hardest case, because wear speeds up.

![Readings, flags and forecast for sensor 11 of test engine 34](docs/images/engine-forecast.png)

## Dashboard

The Power BI report reads the results straight from PostgreSQL.

**Fleet overview:** every engine, ranked by predicted cycles left.

![Fleet overview page](docs/images/dashboard-fleet.png)

**Engine detail:** one sensor of one engine, with its flags and forecast.

![Engine detail page](docs/images/dashboard-engine.png)

**Model performance:** the three models compared.

![Model performance page](docs/images/dashboard-models.png)

## Set up (Windows, PowerShell)

You need Python 3.11 or newer and PostgreSQL 16.

1. Install the packages:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Download `CMAPSSData.zip` from
   [NASA](https://data.nasa.gov/dataset/cmapss-jet-engine-simulated-data) and
   copy `train_FD001.txt`, `test_FD001.txt` and `RUL_FD001.txt` into `data/raw/`.

3. In pgAdmin, create an empty database called `machine_health`.

4. Tell the code how to reach it, with your own password:

   ```powershell
   $env:DATABASE_URL = "postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/machine_health"
   ```

   This lasts until you close the window. If the password has a special
   character such as `@`, write it URL-encoded (`@` is `%40`).

## Run it without Airflow

```powershell
python run_pipeline.py
```

This takes about two minutes and creates its own tables. Each stage also runs
alone: `python -m etl.run`, `python -m models.anomaly`,
`python -m models.forecast` and `python -m models.rul_model`. You can repeat
any of them: each run replaces its rows, so nothing is duplicated.

## Run it on a schedule with Airflow

Airflow runs in Docker Desktop (with WSL2) and writes to the PostgreSQL on your
PC.

1. Copy `.env.example` to `.env` and fill in the two values.
2. Start it. The first start builds an image of about 3.5 GB, so it takes
   a while:

   ```powershell
   docker compose up -d --build
   ```

3. Open <http://localhost:8080> and sign in with `airflow` / `airflow`. The page
   is reachable from your own PC only.
4. Switch on the `machine_health` DAG. It runs once straight away and then
   daily, as long as your PC and Docker are on.

Stop it with `docker compose down`. If the `load` task cannot reach PostgreSQL,
check that `listen_addresses` in `postgresql.conf` is `'*'`, and that
`pg_hba.conf` allows the address named in the error message.

![A green run of all six tasks](docs/images/airflow-green-run.png)

## Open the dashboard

Run the pipeline first, then open `dashboard/MachineHealth.pbip` in Power BI
Desktop. [dashboard/README.md](dashboard/README.md) has the steps.

## Tests

```powershell
pytest
```

The database tests delete rows, so they need a separate database and are
skipped without one. To run them, create `machine_health_test` in pgAdmin and
set `TEST_DATABASE_URL` the same way as `DATABASE_URL`. The DAG test needs
Airflow, so it runs only on GitHub, which runs everything on each push.

## How it works

| File | What it does |
| :--- | :--- |
| `etl/extract.py` | Reads the three text files as they are. |
| `etl/transform.py` | Names the 26 columns, drops the six sensors that never change in the training data, and adds `rul_label` (last cycle minus current cycle). |
| `etl/load.py` | Replaces the rows in one transaction, so a failed load leaves the previous data untouched. |
| `models/anomaly.py` | Compares each reading with the same engine's previous 20 cycles and flags it beyond 3 standard deviations. Adds an Isolation Forest over all sensors. |
| `models/forecast.py` | Picks the three clearest wear sensors and forecasts them for the test engines. |
| `models/rul_model.py` | Builds rolling means and deviations over 5 and 20 cycles, compares three models and saves predictions with risk bands. |
| `dags/machine_health_dag.py` | Runs those steps daily, in order. |
| `sql/schema.sql` | The tables, and the views Power BI reads. |

**Risk bands.** Critical is under 30 predicted cycles left, Warning is 30 to
75, Healthy is above 75. These limits are a design choice, not a NASA standard.

**No test data in training.** Rolling windows only look back. Model settings
are chosen with 5-fold cross-validation on training engines, and all cycles of
an engine stay in the same fold. The true test values sit in their own table
and are read only to score the finished predictions.

## Known limits

- FD001 is simulated data with one operating condition and one fault type.
- The source files never change, so the daily run repeats the same result. With
  live data, the ETL would add new cycles instead of replacing everything.
- Predictions stop at 125 cycles because of the cap, so engines with more life
  left are always underestimated.
- The models are trained again on every run, which is fine for this much data.

More detail: [requirements](docs/PRD.md), [design](docs/DESIGN.md) and
[tech stack](docs/TECH_STACK.md).
