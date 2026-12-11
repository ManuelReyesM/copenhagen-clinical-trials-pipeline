"""Integrity checks run after every pipeline run. Results go to audit.check_results and are shown in the dashboard.

kind:
  zero   must be 0, otherwise FAIL (a bug in the pipeline or a broken join)
  warn   should be 0, otherwise WARN (suspicious data that we keep but report)
  info   a percentage or count to report, never fails
"""
from datetime import datetime, timezone

CHECKS = [
    ("orphan_sites", "zero", "Sites whose trial is not in silver.studies",
     "SELECT count(*) FROM silver.study_sites x LEFT JOIN silver.studies s USING (nct_id) WHERE s.nct_id IS NULL"),
    ("orphan_interventions", "zero", "Interventions whose trial is not in silver.studies",
     "SELECT count(*) FROM silver.study_interventions i LEFT JOIN silver.studies s USING (nct_id) WHERE s.nct_id IS NULL"),
    ("duplicate_trials", "zero", "Trial IDs that appear more than once in silver.studies",
     "SELECT count(*) FROM (SELECT nct_id FROM silver.studies GROUP BY 1 HAVING count(*) > 1)"),
    ("duplicate_sites", "zero", "Same site repeated inside one trial (the quality rule should have removed them)",
     "SELECT count(*) FROM (SELECT nct_id, facility_raw, city FROM silver.study_sites GROUP BY 1, 2, 3 HAVING count(*) > 1)"),
    ("row_reconciliation", "zero", "Trials downloaded (bronze) minus trials kept (silver) minus trials rejected: must balance",
     "SELECT (SELECT count(DISTINCT nct_id) FROM bronze.raw_studies) - (SELECT count(*) FROM silver.studies)"
     " - (SELECT count(DISTINCT nct_id) FROM silver.rejected WHERE action = 'reject')"),
    ("invalid_phase", "zero", "Trials with a max_phase outside 1-4",
     "SELECT count(*) FROM silver.studies WHERE max_phase IS NOT NULL AND max_phase NOT BETWEEN 1 AND 4"),
    ("negative_enrollment", "zero", "Trials with a negative enrollment",
     "SELECT count(*) FROM silver.studies WHERE enrollment < 0"),
    ("odd_start_dates", "warn", "Trials starting before 1990 or more than 5 years in the future",
     "SELECT count(*) FROM silver.studies WHERE start_date < DATE '1990-01-01' OR start_date > current_date + INTERVAL 5 YEAR"),
    ("sites_without_name_pct", "info", "% of Danish sites with no facility name",
     "SELECT round(100.0 * count(*) FILTER (WHERE facility_raw IS NULL) / nullif(count(*), 0), 1) FROM silver.study_sites"),
    ("sites_without_coords_pct", "info", "% of Danish sites with no coordinates (not shown on the map)",
     "SELECT round(100.0 * count(*) FILTER (WHERE lat IS NULL) / nullif(count(*), 0), 1) FROM silver.study_sites"),
    ("unknown_status_pct", "info", "% of trials whose status is UNKNOWN (registry not updated for years)",
     "SELECT round(100.0 * count(*) FILTER (WHERE status = 'UNKNOWN') / nullif(count(*), 0), 1) FROM silver.studies"),
    ("name_groups_to_review", "info",
     "Groups of unmapped site names that share their first three words (possible spelling variants of one site): review",
     "SELECT count(*) FROM (SELECT array_to_string(list_slice(string_split(facility_canon, ' '), 1, 3), ' ') AS k"
     " FROM silver.study_sites WHERE facility_canon = facility_norm GROUP BY 1"
     " HAVING count(DISTINCT facility_canon) > 1 AND count(DISTINCT nct_id) >= 5)"),
]


def run(con, run_id: str) -> list[dict]:
    """Run every check, store the results in audit.check_results and return them."""
    con.execute("CREATE SCHEMA IF NOT EXISTS audit")
    con.execute("""CREATE TABLE IF NOT EXISTS audit.check_results (
        run_id VARCHAR, checked_at TIMESTAMP, check_name VARCHAR, kind VARCHAR, description VARCHAR,
        value DOUBLE, status VARCHAR)""")
    results = []
    for name, kind, description, sql in CHECKS:
        try:
            value = con.execute(sql).fetchone()[0]
            value = float(value) if value is not None else 0.0
            status = "INFO" if kind == "info" else ("PASS" if value == 0 else ("FAIL" if kind == "zero" else "WARN"))
        except Exception as exc:  # a broken check must be visible, not silent
            value, status = float("nan"), "ERROR"
            description += f" [{type(exc).__name__}]"
        results.append({"check_name": name, "kind": kind, "description": description, "value": value, "status": status})
    now = datetime.now(timezone.utc)
    con.executemany("INSERT INTO audit.check_results VALUES (?,?,?,?,?,?,?)", [
        (run_id, now, r["check_name"], r["kind"], r["description"], r["value"], r["status"]) for r in results])
    return results
