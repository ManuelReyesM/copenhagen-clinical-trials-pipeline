-- GOLD views. Group definition: INDUSTRY vs everything else ("non-industry": hospitals, universities, public bodies...).
CREATE SCHEMA IF NOT EXISTS gold;

CREATE OR REPLACE VIEW gold.trials AS
SELECT s.*,
       CASE WHEN sponsor_class = 'INDUSTRY' THEN 'Industry' ELSE 'Non-industry' END AS sponsor_group,
       EXTRACT(year FROM start_date) AS start_year
FROM silver.studies s;

-- Q1: drug trials (max_phase 1-4) per start year, group and phase
CREATE OR REPLACE VIEW gold.q1_trials_by_year_group_phase AS
SELECT start_year, sponsor_group, max_phase, count(*) AS n_trials
FROM gold.trials WHERE max_phase IS NOT NULL AND start_year IS NOT NULL
GROUP BY ALL ORDER BY start_year, sponsor_group, max_phase;

-- Q2: share of each phase within each group
CREATE OR REPLACE VIEW gold.q2_phase_share_by_group AS
SELECT sponsor_group, max_phase, count(*) AS n_trials,
       round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY sponsor_group), 1) AS pct_in_group
FROM gold.trials WHERE max_phase IS NOT NULL
GROUP BY sponsor_group, max_phase ORDER BY sponsor_group, max_phase;

-- Q3: top Copenhagen-area sites: raw names vs unified names (effect of the alias table)
CREATE OR REPLACE VIEW gold.q3_top_sites_unified AS
SELECT coalesce(facility_canon, '(facility not stated)') AS facility_canon, count(DISTINCT nct_id) AS n_trials, count(DISTINCT facility_raw) AS raw_name_variants
FROM silver.study_sites WHERE is_copenhagen_area
GROUP BY facility_canon ORDER BY n_trials DESC;

CREATE OR REPLACE VIEW gold.q3_top_sites_raw AS
SELECT facility_raw, count(DISTINCT nct_id) AS n_trials
FROM silver.study_sites WHERE is_copenhagen_area
GROUP BY facility_raw ORDER BY n_trials DESC;

-- Q4: how many trials end in each status, by group (UNKNOWN = stale registry, report separately)
CREATE OR REPLACE VIEW gold.q4_status_by_group AS
SELECT sponsor_group, status, count(*) AS n_trials
FROM gold.trials WHERE max_phase BETWEEN 1 AND 3
GROUP BY ALL ORDER BY sponsor_group, n_trials DESC;

-- Map: one point per place (rounded coordinates), with trial counts by group. Sites without coordinates are excluded here.
CREATE OR REPLACE VIEW gold.site_map AS
SELECT round(x.lat, 3) AS lat, round(x.lon, 3) AS lon, any_value(x.city) AS city, bool_or(x.is_copenhagen_area) AS copenhagen_area,
       count(DISTINCT x.nct_id) AS n_trials,
       count(DISTINCT x.nct_id) FILTER (WHERE t.sponsor_group = 'Industry') AS n_industry,
       count(DISTINCT x.nct_id) FILTER (WHERE t.sponsor_group = 'Non-industry') AS n_non_industry
FROM silver.study_sites x JOIN gold.trials t USING (nct_id)
WHERE x.lat IS NOT NULL
GROUP BY 1, 2;

-- LEVEL 2 (programs): write after Level 1 works. See src/pipeline/programs.py.