-- Tables for the Machine Health Monitor. Safe to run more than once.
--
-- FD001 numbers its engines 1-100 in BOTH the train and the test file, so
-- engine 1 in train is a different engine from engine 1 in test. Any table
-- that can hold both therefore needs `split` to say which engine it means.

-- One row per engine per flight cycle. Filled by etl/load.py.
-- Sensors 1, 5, 10, 16, 18 and 19 are missing on purpose: they never change
-- in the FD001 training data, so transform.py drops them.
CREATE TABLE IF NOT EXISTS engine_readings (
    split       VARCHAR(5) NOT NULL CHECK (split IN ('train', 'test')),
    engine_id   INTEGER NOT NULL,
    cycle       INTEGER NOT NULL,
    settings_1  DOUBLE PRECISION NOT NULL,
    settings_2  DOUBLE PRECISION NOT NULL,
    settings_3  DOUBLE PRECISION NOT NULL,
    sensor_2    DOUBLE PRECISION NOT NULL,
    sensor_3    DOUBLE PRECISION NOT NULL,
    sensor_4    DOUBLE PRECISION NOT NULL,
    sensor_6    DOUBLE PRECISION NOT NULL,
    sensor_7    DOUBLE PRECISION NOT NULL,
    sensor_8    DOUBLE PRECISION NOT NULL,
    sensor_9    DOUBLE PRECISION NOT NULL,
    sensor_11   DOUBLE PRECISION NOT NULL,
    sensor_12   DOUBLE PRECISION NOT NULL,
    sensor_13   DOUBLE PRECISION NOT NULL,
    sensor_14   DOUBLE PRECISION NOT NULL,
    sensor_15   DOUBLE PRECISION NOT NULL,
    sensor_17   DOUBLE PRECISION NOT NULL,
    sensor_20   DOUBLE PRECISION NOT NULL,
    sensor_21   DOUBLE PRECISION NOT NULL,
    rul_label   INTEGER,  -- cycles left before failure; NULL for test rows
    PRIMARY KEY (split, engine_id, cycle)
);

-- True cycles left after each test engine's last reading (RUL_FD001.txt).
-- Kept apart from engine_readings so the answers cannot slip into training.
CREATE TABLE IF NOT EXISTS test_rul (
    engine_id   INTEGER PRIMARY KEY,
    true_rul    INTEGER NOT NULL
);

-- The tables below are filled by the scripts in models/.

-- One row per flag. For the Isolation Forest `sensor` is 'all', because it
-- judges all sensors of a cycle together.
CREATE TABLE IF NOT EXISTS anomalies (
    split       VARCHAR(5) NOT NULL CHECK (split IN ('train', 'test')),
    engine_id   INTEGER NOT NULL,
    cycle       INTEGER NOT NULL,
    sensor      VARCHAR(20) NOT NULL,
    score       DOUBLE PRECISION NOT NULL,
    method      VARCHAR(10) NOT NULL CHECK (method IN ('zscore', 'iforest')),
    -- TRUE when both methods flagged this engine at this cycle
    both_methods BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (split, engine_id, cycle, sensor, method)
);
-- For databases created before both_methods existed.
ALTER TABLE anomalies ADD COLUMN IF NOT EXISTS both_methods BOOLEAN NOT NULL DEFAULT FALSE;

CREATE TABLE IF NOT EXISTS sensor_forecasts (
    split       VARCHAR(5) NOT NULL CHECK (split IN ('train', 'test')),
    engine_id   INTEGER NOT NULL,
    sensor      VARCHAR(20) NOT NULL,
    cycle       INTEGER NOT NULL,
    forecast    DOUBLE PRECISION NOT NULL,
    lower       DOUBLE PRECISION NOT NULL,
    upper       DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (split, engine_id, sensor, cycle)
);

-- Test engines only, so no `split` is needed here.
CREATE TABLE IF NOT EXISTS rul_predictions (
    engine_id      INTEGER NOT NULL,
    predicted_rul  DOUBLE PRECISION NOT NULL,
    true_rul       INTEGER NOT NULL,
    risk_band      VARCHAR(10) NOT NULL
                   CHECK (risk_band IN ('Critical', 'Warning', 'Healthy')),
    model          VARCHAR(50) NOT NULL,
    run_date       DATE NOT NULL,
    PRIMARY KEY (engine_id, model, run_date)
);

-- How each model scored. Settings are chosen on validation_rmse (training
-- engines only); the test scores are only reported.
CREATE TABLE IF NOT EXISTS model_metrics (
    model            VARCHAR(50) NOT NULL,
    run_date         DATE NOT NULL,
    settings         VARCHAR(100) NOT NULL,
    validation_rmse  DOUBLE PRECISION NOT NULL,
    test_rmse        DOUBLE PRECISION NOT NULL,
    test_mae         DOUBLE PRECISION NOT NULL,
    is_selected      BOOLEAN NOT NULL,  -- the model the fleet page shows
    PRIMARY KEY (model, run_date)
);

-- Views for Power BI, so the dashboard needs no logic of its own.

-- Every model's predictions from the newest run.
CREATE OR REPLACE VIEW latest_predictions AS
SELECT p.engine_id, p.model, p.predicted_rul, p.true_rul, p.risk_band,
       p.predicted_rul - p.true_rul AS error, m.is_selected, p.run_date
FROM rul_predictions p
JOIN model_metrics m USING (model, run_date)
WHERE p.run_date = (SELECT MAX(run_date) FROM model_metrics);

-- One row per test engine, from the selected model.
CREATE OR REPLACE VIEW fleet_overview AS
SELECT p.engine_id, r.last_cycle, p.predicted_rul, p.risk_band,
       CASE p.risk_band WHEN 'Critical' THEN 1 WHEN 'Warning' THEN 2 ELSE 3 END
           AS risk_order,
       p.model, p.run_date
FROM latest_predictions p
JOIN (SELECT engine_id, MAX(cycle) AS last_cycle
      FROM engine_readings WHERE split = 'test' GROUP BY engine_id) r
    USING (engine_id)
WHERE p.is_selected;

-- One row per model, from the newest run.
CREATE OR REPLACE VIEW latest_metrics AS
SELECT model, settings, validation_rmse, test_rmse, test_mae, is_selected, run_date
FROM model_metrics
WHERE run_date = (SELECT MAX(run_date) FROM model_metrics);

-- Test engines, one row per engine, sensor and cycle. Past
-- cycles have a reading (and anomaly_reading where a z-score flag was raised);
-- the 20 future cycles have the forecast and its interval.
CREATE OR REPLACE VIEW engine_detail AS
SELECT r.engine_id, s.sensor, r.cycle, s.reading,
       CASE WHEN a.engine_id IS NOT NULL THEN s.reading END AS anomaly_reading,
       NULL::DOUBLE PRECISION AS forecast,
       NULL::DOUBLE PRECISION AS lower,
       NULL::DOUBLE PRECISION AS upper
FROM engine_readings r
CROSS JOIN LATERAL jsonb_each_text(to_jsonb(r)) AS j(sensor, value)
CROSS JOIN LATERAL (SELECT j.sensor, j.value::DOUBLE PRECISION AS reading
                    WHERE j.sensor LIKE 'sensor%') s
LEFT JOIN anomalies a
    ON a.split = r.split AND a.engine_id = r.engine_id AND a.cycle = r.cycle
   AND a.sensor = s.sensor AND a.method = 'zscore'
WHERE r.split = 'test'
UNION ALL
SELECT engine_id, sensor, cycle, NULL, NULL, forecast, lower, upper
FROM sensor_forecasts
WHERE split = 'test';
