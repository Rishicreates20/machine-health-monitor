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

-- The tables below are filled by the models on Days 4 and 5.

CREATE TABLE IF NOT EXISTS anomalies (
    split       VARCHAR(5) NOT NULL CHECK (split IN ('train', 'test')),
    engine_id   INTEGER NOT NULL,
    cycle       INTEGER NOT NULL,
    sensor      VARCHAR(20) NOT NULL,
    score       DOUBLE PRECISION NOT NULL,
    method      VARCHAR(10) NOT NULL CHECK (method IN ('zscore', 'iforest')),
    PRIMARY KEY (split, engine_id, cycle, sensor, method)
);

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
