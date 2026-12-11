-- Layers: bronze (raw) -> silver (clean, validated) -> gold (answers) + audit.
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE IF NOT EXISTS silver.studies (
    nct_id VARCHAR PRIMARY KEY, title VARCHAR, status VARCHAR, start_date DATE, start_date_precision VARCHAR,
    phases_raw VARCHAR, max_phase INTEGER,
    sponsor_raw VARCHAR, sponsor_norm VARCHAR, sponsor_canon VARCHAR, sponsor_class VARCHAR, enrollment INTEGER
);
CREATE TABLE IF NOT EXISTS silver.study_sites (
    nct_id VARCHAR, facility_raw VARCHAR, facility_norm VARCHAR, facility_canon VARCHAR,
    city VARCHAR, city_norm VARCHAR, is_copenhagen_area BOOLEAN, country VARCHAR, site_status VARCHAR, lat DOUBLE, lon DOUBLE
);
CREATE TABLE IF NOT EXISTS silver.study_interventions (
    nct_id VARCHAR, intervention_raw VARCHAR, intervention_norm VARCHAR, intervention_type VARCHAR
);
CREATE TABLE IF NOT EXISTS silver.rejected (
    run_id VARCHAR, nct_id VARCHAR, rule VARCHAR, action VARCHAR, detail VARCHAR
);
CREATE TABLE IF NOT EXISTS audit.pipeline_runs (
    run_id VARCHAR, layer VARCHAR, started_at TIMESTAMP, finished_at TIMESTAMP,
    rows_in BIGINT, rows_out BIGINT, rows_rejected BIGINT
);
