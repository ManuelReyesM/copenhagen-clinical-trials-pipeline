import pandas as pd

from src.pipeline.programs import classify, clean_drug, cohorts, funnel, summary


def test_clean_drug():
    assert clean_drug("Semaglutide 1 mg tablet (Rybelsus)") == "semaglutide"
    assert clean_drug("Placebo matching semaglutide") is None
    assert clean_drug("Standard of care") is None
    assert clean_drug("X") is None


def _pt():
    d = pd.Timestamp
    rows = [  # nct, sponsor, group, phase, start, status, drug
        ("1", "A", "Industry", 1, d("2015-01-01"), "COMPLETED", "d1"),
        ("2", "A", "Industry", 2, d("2016-01-01"), "COMPLETED", "d1"),   # d1: 1->2 advanced after 12 months
        ("3", "A", "Industry", 1, d("2012-01-01"), "COMPLETED", "d2"),   # d2: stalled (old, no active)
        ("4", "A", "Industry", 1, d("2026-03-01"), "COMPLETED", "d3"),   # d3: too early
        ("5", "A", "Industry", 1, d("2019-01-01"), "RECRUITING", "d4"),  # d4: still active
        ("6", "B", "Non-industry", 1, d("2010-01-01"), "COMPLETED", "d5"),
        ("7", "B", "Non-industry", 3, d("2011-01-01"), "COMPLETED", "d5"),  # d5: skips phase 2, 1->3 advanced
    ]
    return pd.DataFrame(rows, columns=["nct_id", "sponsor_canon", "sponsor_group", "max_phase", "start_date",
                                       "status", "drug"])


def test_progression():
    pt = _pt()
    c, thr = classify(cohorts(pt), pd.Timestamp("2026-12-01"), pct="max")
    p1 = c[c.k == 1].set_index("drug")
    assert p1.loc["d1", "outcome"] == "Advanced" and round(p1.loc["d1", "gap_months"]) == 12
    assert p1.loc["d5", "outcome"] == "Advanced"           # jumping straight to phase 3 counts as advancing
    assert p1.loc["d2", "outcome"] == "Stalled"            # 14 years without advancing > max observed gap
    assert p1.loc["d3", "outcome"] == "Too early to tell"  # 9 months < max observed gap (12 months)
    assert p1.loc["d4", "outcome"] == "Still active"
    assert not summary(c).empty and not funnel(pt).empty
