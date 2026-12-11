import json
from pathlib import Path

import duckdb

from src.pipeline import transform
from src.pipeline.aliases import canonical_org
from src.pipeline.normalize import normalize_name

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "study_sample.json").read_text(encoding="utf-8"))


def _study(nct, sponsor="Rigshospitalet", country="Denmark", city="Copenhagen", date="2024-03"):
    s = json.loads(json.dumps(FIXTURE))
    p = s["protocolSection"]
    p["identificationModule"]["nctId"] = nct
    p["sponsorCollaboratorsModule"]["leadSponsor"] = {"name": sponsor, "class": "INDUSTRY"} if sponsor else {}
    p["contactsLocationsModule"]["locations"] = [{"facility": "Some Hospital", "city": city, "country": country}]
    p["statusModule"]["startDateStruct"] = {"date": date} if date else {}
    return s


def test_aliases():
    assert canonical_org(normalize_name("Copenhagen University Hospital, Rigshospitalet")) == "Rigshospitalet"
    assert canonical_org(normalize_name("Novo Nordisk A/S")) == "Novo Nordisk"
    assert canonical_org(normalize_name("Copenhagen University Hospital, Denmark")) == "Copenhagen University Hospital (unspecified)"
    assert canonical_org("some small clinic") == "some small clinic"


def test_silver_end_to_end():
    con = duckdb.connect(":memory:")
    con.execute("CREATE SCHEMA bronze")
    con.execute("CREATE TABLE bronze.raw_studies (run_id VARCHAR, fetched_at TIMESTAMP, nct_id VARCHAR, payload VARCHAR)")
    rows = [
        ("r1", "2026-01-01", "NCT1", _study("NCT1")),
        ("r2", "2026-01-02", "NCT1", _study("NCT1")),                          # duplicate download
        ("r2", "2026-01-02", "NCT2", _study("NCT2", sponsor=None)),            # rejected: no sponsor
        ("r2", "2026-01-02", "NCT3", _study("NCT3", country="Austria", city="Vienna")),  # rejected: no DK site
        ("r2", "2026-01-02", "NCT4", _study("NCT4", date=None)),               # kept, flagged
        ("r2", "2026-01-02", "NCT5", _study("NCT5", date="2020-11-11", city="Aarhus")),  # rejected: not Copenhagen area
    ]
    con.executemany("INSERT INTO bronze.raw_studies VALUES (?,?,?,?)", [(a, b, c, json.dumps(d)) for a, b, c, d in rows])
    result = transform.run(con, "test")
    assert result == {"in": 5, "out": 2, "rejected": 3}
    assert con.execute("SELECT count(*) FROM silver.studies").fetchone()[0] == 2
    rules = dict(con.execute("SELECT rule, count(*) FROM silver.rejected GROUP BY rule").fetchall())
    assert rules["missing_sponsor"] == 1 and rules["no_copenhagen_site"] == 2 and rules["missing_start_date"] == 1
    d = con.execute("SELECT start_date, start_date_precision FROM silver.studies WHERE nct_id='NCT1'").fetchone()
    assert str(d[0]) == "2024-03-01" and d[1] == "month"
