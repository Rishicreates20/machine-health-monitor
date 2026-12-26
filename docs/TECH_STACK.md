# Technology Stack (TECH_STACK.md)

## 1. Core Stack
| Layer | Tool / Library | Purpose |
| :--- | :--- | :--- |
| Language | Python 3.11+ | ETL, analytics, ML, and testing |
| Data Processing | `pandas`, `numpy` | Data cleaning, flat-sensor drop, rolling features |
| Database | PostgreSQL 16 (Windows native) + `pgAdmin` | Relational store for readings and model outputs |
| DB Driver / ORM | `sqlalchemy`, `psycopg2-binary` | Schema creation and idempotent loads |
| Orchestration | Apache Airflow (Docker Desktop + WSL2) | Daily DAG scheduling (Fallback: Prefect) |
| Anomaly & ML | `scikit-learn`, `xgboost` | Isolation Forest, Linear, Random Forest, XGBoost |
| Time Series | `statsmodels` | Exponential Smoothing / ARIMA 20-cycle forecasts |
| BI Dashboard | Power BI Desktop (Windows) | Live 3-page fleet monitoring dashboard |
| Testing & CI | `pytest`, GitHub Actions | Automated unit tests on every push |

## 2. Environment Notes (Windows)
- **PostgreSQL 16:** Installed natively on Windows.
- **Airflow:** Runs inside Linux containers via Docker Desktop on WSL2 using a smaller version of the official `docker-compose.yaml` (LocalExecutor, no Redis or Celery worker).
- **Fallback Plan:** If Docker performance blocks progress on Day 3, switch to **Prefect** running natively on Windows (time-boxed to half a day).

## 3. Repository Layout
```text
machine-health-monitor/
├── data/raw/             # CMAPSS text files (git-ignored)
├── etl/                  # extract.py, transform.py, load.py
├── models/               # anomaly.py, forecast.py, rul_model.py
├── dags/                 # machine_health_dag.py
├── sql/                  # schema.sql
├── dashboard/            # MachineHealth.pbip (Power BI project)
├── tests/                # pytest tests
├── notebooks/            # exploration only
├── docs/                 # PRD.md, DESIGN.md, TECH_STACK.md
├── docker-compose.yaml
└── README.md
```

## 4. Connection String Pattern (Airflow -> Windows Postgres)
```text
postgresql+psycopg2://<user>:<password>@host.docker.internal:5432/<db_name>
```
