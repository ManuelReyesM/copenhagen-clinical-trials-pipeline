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
    study, sites, interventions = flatten_study(json.loads(FIXTURE.read_text()))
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