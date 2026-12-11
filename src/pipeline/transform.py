"""SILVER: flatten bronze JSON into tables, validate, and reject bad rows with a reason.

Written against the public API v2 structure but not yet checked against a real response:
run extract first and fix the paths below if the JSON differs.
"""
import json
from datetime import date, datetime, timezone

from . import config, quality
from .aliases import canonical_org
from .normalize import normalize_name
from .phases import max_phase


def is_copenhagen_area(city: str | None) -> bool:
    norm = normalize_name(city)
    return bool(norm) and norm.split()[0] in config.COPENHAGEN_AREA


def flatten_study(payload: dict) -> tuple[dict, list[dict], list[dict]]:
    """Return (study_row, site_rows, intervention_rows) from one raw study JSON."""
    p = payload.get("protocolSection", {})
    ident = p.get("identificationModule", {})
    status = p.get("statusModule", {})
    sponsor = p.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {})
    design = p.get("designModule", {})
    phases = design.get("phases", [])
    nct = ident.get("nctId")
    study = {
        "nct_id": nct,
        "title": ident.get("briefTitle"),
        "status": status.get("overallStatus"),
        "start_date_raw": status.get("startDateStruct", {}).get("date"),
        "phases_raw": ",".join(phases) or None,
        "max_phase": max_phase(phases),
        "sponsor_raw": sponsor.get("name"),
        "sponsor_norm": normalize_name(sponsor.get("name")),
        "sponsor_canon": canonical_org(normalize_name(sponsor.get("name"))),
        "sponsor_class": sponsor.get("class"),
        "enrollment": design.get("enrollmentInfo", {}).get("count"),
    }
    sites = [
        {
            "nct_id": nct,
            "facility_raw": loc.get("facility"),
            "facility_norm": normalize_name(loc.get("facility")),
            "facility_canon": canonical_org(normalize_name(loc.get("facility"))),
            "city": loc.get("city"),
            "city_norm": normalize_name(loc.get("city")),
            "is_copenhagen_area": is_copenhagen_area(loc.get("city")),
            "country": loc.get("country"),
            "site_status": loc.get("status"),
            "lat": (loc.get("geoPoint") or {}).get("lat"),
            "lon": (loc.get("geoPoint") or {}).get("lon"),
        }
        for loc in p.get("contactsLocationsModule", {}).get("locations", [])
    ]
    interventions = [
        {
            "nct_id": nct,
            "intervention_raw": iv.get("name"),
            "intervention_norm": normalize_name(iv.get("name")),
            "intervention_type": iv.get("type"),
        }
        for iv in p.get("armsInterventionsModule", {}).get("interventions", [])
    ]
    return study, sites, interventions


def parse_start_date(raw: str | None) -> tuple[date | None, str | None]:
    """'YYYY-MM-DD' -> (date, 'day'); 'YYYY-MM' -> (first day of month, 'month'); otherwise (None, None)."""
    if not raw:
        return None, None
    try:
        if len(raw) == 10:
            return datetime.strptime(raw, "%Y-%m-%d").date(), "day"
        if len(raw) == 7:
            return datetime.strptime(raw + "-01", "%Y-%m-%d").date(), "month"
    except ValueError:
        pass
    return None, None


def run(con, run_id: str) -> dict:
    """BRONZE -> SILVER. Rebuilds the silver tables from the latest copy of every study."""
    started = datetime.now(timezone.utc)
    con.execute((config.ROOT / "sql" / "schema.sql").read_text())
    # Silver is fully rebuilt on every run; dropping (not deleting) also applies schema changes such as new columns.
    for table in ("studies", "study_sites", "study_interventions", "rejected"):
        con.execute(f"DROP TABLE IF EXISTS silver.{table}")
    con.execute((config.ROOT / "sql" / "schema.sql").read_text())

    # One row per study even if bronze holds several downloads: keep the most recent.
    payloads = con.execute("""
        SELECT payload FROM bronze.raw_studies
        QUALIFY row_number() OVER (PARTITION BY nct_id ORDER BY fetched_at DESC) = 1
    """).fetchall()

    studies, sites_out, ivs_out, issues_out = [], [], [], []
    rejected_studies = 0
    for (payload,) in payloads:
        study, sites, interventions = flatten_study(json.loads(payload))
        study["start_date"], study["start_date_precision"] = parse_start_date(study["start_date_raw"])
        dk_sites = [s for s in sites if s["country"] == config.COUNTRY]
        dk_sites, issues = quality.dedupe_sites(study["nct_id"], dk_sites)
        issues += quality.evaluate(study, dk_sites)
        issues_out += issues
        if any(i.action == "reject" for i in issues):
            rejected_studies += 1
            continue
        studies.append(study)
        sites_out += dk_sites
        ivs_out += interventions

    def insert_many(sql, rows):
        if rows:  # DuckDB's executemany refuses an empty list
            con.executemany(sql, rows)

    insert_many("INSERT INTO silver.studies VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", [(
        s["nct_id"], s["title"], s["status"], s["start_date"], s["start_date_precision"], s["phases_raw"],
        s["max_phase"], s["sponsor_raw"], s["sponsor_norm"], s["sponsor_canon"], s["sponsor_class"],
        s["enrollment"]) for s in studies])
    insert_many("INSERT INTO silver.study_sites VALUES (?,?,?,?,?,?,?,?,?,?,?)", [(
        x["nct_id"], x["facility_raw"], x["facility_norm"], x["facility_canon"], x["city"], x["city_norm"],
        x["is_copenhagen_area"], x["country"], x["site_status"], x["lat"], x["lon"]) for x in sites_out])
    insert_many("INSERT INTO silver.study_interventions VALUES (?,?,?,?)", [(
        i["nct_id"], i["intervention_raw"], i["intervention_norm"], i["intervention_type"]) for i in ivs_out])
    insert_many("INSERT INTO silver.rejected VALUES (?,?,?,?,?)", [(
        run_id, i.nct_id, i.rule, i.action, i.detail) for i in issues_out])
    con.execute("INSERT INTO audit.pipeline_runs VALUES (?,?,?,?,?,?,?)", [
        run_id, "silver", started, datetime.now(timezone.utc), len(payloads), len(studies), rejected_studies])
    return {"in": len(payloads), "out": len(studies), "rejected": rejected_studies}