# Product Requirements Document (PRD): Machine Health Monitor

**Owner:** Rishi  
**Timeline:** Dec 24 – Dec 30, 2026 (Spare day: Dec 31, 2026)  
**Repository:** `machine-health-monitor`  
**Dataset:** NASA C-MAPSS Turbofan Engine Degradation Simulation (`FD001`)

## 1. Product Vision
Build an end-to-end predictive maintenance pipeline that loads jet-engine sensor data into PostgreSQL via a scheduled Airflow ETL, detects sensor anomalies, forecasts degrading sensor trends, predicts Remaining Useful Life (RUL), and visualizes fleet health on a live 3-page Power BI dashboard.

## 2. Strategic Goals
Ship one tested, reproducible repository that covers scheduled ETL, anomaly detection, forecasting, tabular machine learning and dashboarding on real data.

## 3. Functional Requirements
- **FR-1 (ETL Ingestion):** Read `train_FD001.txt`, `test_FD001.txt`, and `RUL_FD001.txt`. Name 26 columns, drop constant FD001 sensors, calculate training RUL (`last_cycle - current_cycle`), and load idempotently into PostgreSQL.
- **FR-2 (Orchestration):** Wrap ETL and modeling tasks in a daily Airflow DAG (`extract >> transform >> load >> detect_anomalies >> forecast >> predict_rul`) via Docker Compose (fallback: Prefect on Windows).
- **FR-3 (Anomaly Detection):** Rolling z-score (>3 std) per engine/sensor AND Isolation Forest across active sensors; persist results and agreement to PostgreSQL.
- **FR-4 (Forecasting):** Forecast 2–3 degrading sensors 20 cycles ahead with confidence intervals using Statsmodels exponential smoothing (or ARIMA).
- **FR-5 (RUL Modeling):** Build 5- and 20-cycle rolling mean/std features and cap training RUL at 125 cycles. Train Linear Regression baseline, Random Forest, and XGBoost. Evaluate RMSE honestly on the 100 test engines without tuning on the test set.
- **FR-6 (Risk Banding):** Critical (<30 cycles), Warning (30–75 cycles), Healthy (>75 cycles).
- **FR-7 (Dashboard):** 3-page Power BI dashboard connected live to PostgreSQL (Fleet Overview, Engine Detail, Model Performance).
- **FR-8 (Testing & CI):** pytest suite verifying column naming, flat-sensor removal, RUL math, and idempotent loads, automated via GitHub Actions.

## 4. Non-Functional Requirements
- Idempotent loads (no duplicate rows on re-run).
- Zero test-set data leakage.
- Plain Python execution verified locally before containerizing with Airflow.
- Honest metrics recorded strictly from actual runs.

## 5. Out of Scope (v1)
- Real-time streaming ingestion (Kafka/Spark).
- Subsets FD002–FD004 (FD003 optional only if spare time remains).
- Deep learning sequence models (LSTM/Transformers).
- Cloud hosting / deployment.
