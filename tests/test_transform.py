import json
from pathlib import Path

from src.pipeline.normalize import normalize_name
from src.pipeline.transform import flatten_study

FIXTURE = Path(__file__).parent / "fixtures" / "study_sample.json"


def test_normalize_basic():
    assert normalize_name("  Rigshospitalet ") == "rigshospitalet"
    assert normalize_name("Novo Nordisk A/S") == "novo nordisk"
    assert normalize_name("Århus Universitetshospital") == "aarhus universitetshospital"
    assert normalize_name("") is None and normalize_name(None) is None


def test_flatten_study():
    study, sites, interventions = flatten_study(json.loads(FIXTURE.read_text(encoding="utf-8")))
    assert study["nct_id"] == "NCT00000001"
    assert study["max_phase"] == 2 and study["sponsor_class"] == "OTHER" and study["enrollment"] == 120
    assert len(sites) == 2 and sites[0]["facility_norm"] == "rigshospitalet"
    assert all(x["is_copenhagen_area"] for x in sites)  # "Copenhagen" and "København"
    assert sites[1]["facility_canon"] == "Rigshospitalet"
    assert sites[0]["lat"] == 55.6761 and sites[1]["lat"] is None  # missing geoPoint stays None
    assert interventions[0]["intervention_norm"] == "drug x"


def test_max_phase():
    from src.pipeline.phases import max_phase
    assert max_phase(["PHASE1", "PHASE2"]) == 2
    assert max_phase(["EARLY_PHASE1"]) == 1
    assert max_phase(["NA"]) is None and max_phase([]) is None and max_phase(None) is None


def test_alias_order():
    from src.pipeline.aliases import canonical_org
    assert canonical_org("novo nordisk investigational site") == "Sponsor placeholder site (hospital not named)"
    assert canonical_org("novo nordisk") == "Novo Nordisk"
    assert canonical_org("university copenhagen frederiksberg campus") == "University of Copenhagen"
    assert canonical_org("frederiksberg hospital") == "Bispebjerg and Frederiksberg Hospital"
    assert canonical_org("frederiksberg university hospital") == "Bispebjerg and Frederiksberg Hospital"
    assert canonical_org("rigshospitalet research site") == "Rigshospitalet"


def test_audit_logs_every_layer(tmp_path):
    from datetime import datetime, timezone

    import duckdb

    from src.pipeline.audit import log
    con = duckdb.connect(str(tmp_path / "x.duckdb"))
    for layer in ("bronze", "silver", "gold"):
        log(con, "r1", layer, datetime.now(timezone.utc), 1, 1)
    assert con.execute("SELECT count(DISTINCT layer) FROM audit.pipeline_runs").fetchone()[0] == 3


def test_integrity_checks_detect_problems(tmp_path):
    import duckdb

    from src.pipeline import checks
    con = duckdb.connect(str(tmp_path / "c.duckdb"))
    con.execute((Path(__file__).parents[1] / "sql" / "schema.sql").read_text(encoding="utf-8"))
    con.execute("CREATE SCHEMA bronze; CREATE TABLE bronze.raw_studies (run_id VARCHAR, fetched_at TIMESTAMP, nct_id VARCHAR, payload VARCHAR)")
    con.execute("INSERT INTO bronze.raw_studies VALUES ('r', now(), 'N1', '{}')")
    con.execute("INSERT INTO silver.studies (nct_id, status, start_date, max_phase) VALUES ('N1', 'COMPLETED', DATE '1985-01-01', 2)")
    con.execute("INSERT INTO silver.study_sites (nct_id, facility_raw, city) VALUES ('N1', 'A', 'Copenhagen'), ('N9', 'B', 'Copenhagen')")
    res = {r["check_name"]: r["status"] for r in checks.run(con, "r1")}
    assert res["orphan_sites"] == "FAIL"        # N9 has no trial
    assert res["odd_start_dates"] == "WARN"     # 1985
    assert res["row_reconciliation"] == "PASS"  # 1 downloaded = 1 kept + 0 rejected
    assert res["duplicate_trials"] == "PASS"
    assert "ERROR" not in res.values()
