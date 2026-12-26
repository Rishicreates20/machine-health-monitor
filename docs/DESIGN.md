# System Architecture & Design (DESIGN.md)

## 1. Architecture Overview
```
Airflow DAG (Docker / WSL2)  --triggers-->  Python ETL & Models
NASA C-MAPSS (raw text)  -->  Python ETL  -->  PostgreSQL 16  -->  Power BI (3 pages)
                                                   ^    |
                                                   |    v
                                           Models (anomaly, forecast, RUL)
```

- **Local-First Principle:** Build and verify each stage as plain Python on Windows before wrapping inside Airflow.
- **Container Bridge:** Airflow containers reach native Windows PostgreSQL using `host.docker.internal:5432`.

## 2. Database Schema (`sql/schema.sql`)
FD001 numbers its engines 1 to 100 in both the train and the test file, so tables that can hold both have a `split` column.

1. **`engine_readings`**: `split`, `engine_id`, `cycle`, `settings_1..3`, 15 active sensors, `rul_label` (train only)
2. **`test_rul`**: `engine_id`, `true_rul`. Kept apart so the answers cannot slip into training.
3. **`anomalies`**: `split`, `engine_id`, `cycle`, `sensor` (`all` for the Isolation Forest), `score`, `method` (`zscore` / `iforest`), `both_methods`
4. **`sensor_forecasts`**: `split`, `engine_id`, `sensor`, `cycle`, `forecast`, `lower`, `upper`
5. **`rul_predictions`**: `engine_id`, `predicted_rul`, `true_rul`, `risk_band`, `model`, `run_date`
6. **`model_metrics`**: `model`, `run_date`, `settings`, `validation_rmse`, `test_rmse`, `test_mae`, `is_selected`

Power BI reads four views: `fleet_overview`, `engine_detail`, `latest_predictions` and `latest_metrics`.

## 3. Modeling & Analytics Design
- **Anomaly Detection (`models/anomaly.py`):** Combines univariate rolling z-scores (>3 rolling standard deviations) with multivariate Isolation Forest to catch both single-sensor spikes and combined odd behavior.
- **Sensor Forecasting (`models/forecast.py`):** Selects 2–3 sensors showing the clearest degradation trend toward failure; fits Statsmodels Exponential Smoothing per engine to project 20 cycles forward with uncertainty intervals.
- **RUL Prediction (`models/rul_model.py`):**
  - Target capping: Piecewise linear RUL capped at **125 cycles** (early engine life exhibits minimal wear).
  - Features: Rolling mean and rolling std over **5** and **20** cycles.
  - Validation: Split by `engine_id` within training data only; never tune on `test_FD001.txt`.
  - Models compared: Linear Regression (baseline) vs Random Forest vs XGBoost using RMSE.
- **Risk Bands:**
  - `Critical`: predicted RUL < 30 cycles
  - `Warning`: 30 <= predicted RUL <= 75 cycles
  - `Healthy`: predicted RUL > 75 cycles

## 4. Power BI 3-Page Dashboard Design
- **Page 1 — Fleet Overview:** Count of engines per risk band and ranked engine list sorted by predicted RUL.
- **Page 2 — Engine Detail:** Sensor trends overlaid with anomaly markers and 20-cycle forecast confidence bands, slicer by `engine_id`.
- **Page 3 — Model Performance:** Predicted vs True RUL scatter plot and RMSE comparison bar chart per model.
