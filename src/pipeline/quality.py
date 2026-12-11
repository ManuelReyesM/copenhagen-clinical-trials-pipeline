"""Data quality rules. Every issue is written to silver.rejected with an ACTION:
  reject = the study is left out of silver     flag = kept, but listed so the report can count it
  fixed  = the pipeline repaired it            (see docs/data_quality_report.md)
"""
from dataclasses import dataclass


@dataclass
class Issue:
    nct_id: str | None
    rule: str
    action: str
    detail: str = ""


def dedupe_sites(nct_id: str, sites: list[dict]) -> tuple[list[dict], list[Issue]]:
    """Same study + facility + city listed more than once -> keep one."""
    seen, clean, issues = set(), [], []
    for s in sites:
        key = (s["facility_norm"], s["city_norm"])
        if key in seen:
            issues.append(Issue(nct_id, "duplicate_site", "fixed", f"{s['facility_raw']} / {s['city']}"))
            continue
        seen.add(key)
        clean.append(s)
    return clean, issues


def evaluate(study: dict, sites: list[dict]) -> list[Issue]:
    """Study-level rules. `sites` are the Danish sites of the study (after dedupe)."""
    nct = study.get("nct_id")
    issues = []
    if not nct:
        issues.append(Issue(nct, "missing_nct_id", "reject"))
    if not study.get("sponsor_raw"):
        issues.append(Issue(nct, "missing_sponsor", "reject"))
    if not any(s["is_copenhagen_area"] for s in sites):
        issues.append(Issue(nct, "no_copenhagen_site", "reject",
                            "query.locn is a text match; the study has no Danish site in the Copenhagen area"))
    if study.get("start_date") is None:
        issues.append(Issue(nct, "missing_start_date", "flag"))
    if study.get("status") == "UNKNOWN":
        issues.append(Issue(nct, "unknown_status", "flag", "registry not verified for 2+ years"))
    return issues
