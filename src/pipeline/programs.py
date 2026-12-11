"""LEVEL 2: development programs and phase progression.

A *program* is approximated as sponsor + drug (interventions of type DRUG / BIOLOGICAL). ClinicalTrials.gov has no
program identifier, so this is a proxy and it is NOT the real development history:
  - we only see trials with a site in the Copenhagen area (a program may run its phase 2 abroad);
  - drug names are free text; we strip doses, formulations and generic arms (placebo, standard of care...);
  - the same sponsor + drug can cover different indications.

Definitions (all dates are trial start dates; a trial's phase is its HIGHEST phase, Phase 1/2 counts as 2):
  - Cohort for phase k: programs with at least one trial of phase k with a known start date. t_k = first such start.
  - Advanced:  there is a trial of phase > k that starts on or after t_k.  Gap = that first start - t_k (months).
  - Still active: not advanced, but some trial of phase >= k is recruiting / active / not yet recruiting.
  - Stalled:   not advanced, no active trial, and more than THRESHOLD months since t_k.
  - Too early: not advanced, no active trial, but t_k is more recent than THRESHOLD (right-censored).
THRESHOLD is taken from the observed gaps of programs that did advance (a percentile, or the maximum). Because only
completed advances are observed, gaps are biased short: report the threshold as a working definition, not a truth.
"""
from __future__ import annotations

import re

import pandas as pd

ACTIVE = {"RECRUITING", "ACTIVE_NOT_RECRUITING", "ENROLLING_BY_INVITATION", "NOT_YET_RECRUITING"}
TRANSITIONS = {1: "Phase 1 → 2", 2: "Phase 2 → 3", 3: "Phase 3 → 4"}
OUTCOMES = ["Advanced", "Still active", "Stalled", "Too early to tell"]

_PARENS = re.compile(r"\(.*?\)|\[.*?\]")
_DOSE = re.compile(r"\b\d+([.,]\d+)?\s*(mg|mcg|µg|ug|g|kg|ml|l|iu|u|%|units?)(/(kg|ml|m2|day|d))?\b")
_FORM = re.compile(r"\b(tablets?|capsules?|injections?|oral|solutions?|infusions?|intravenous|subcutaneous|iv|sc|"
                   r"cream|gel|patch|spray|suspension|powder|drops|film|coated|dose|doses|daily|weekly)\b")
# arms that are not a drug under study
_GENERIC = re.compile(r"\b(placebo|sham|saline|vehicle|standard|usual care|control|no treatment|no intervention|"
                      r"best supportive care|chemotherapy|comparator|sodium chloride|normal)\b")


def clean_drug(raw: str | None) -> str | None:
    """Drug name stripped of doses, formulations and brackets; None for generic or empty arms."""
    if not raw:
        return None
    s = raw.lower()
    if _GENERIC.search(s):
        return None
    s = _PARENS.sub(" ", s)
    s = _DOSE.sub(" ", s)
    s = _FORM.sub(" ", s)
    s = re.sub(r"[^a-z0-9\- ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" -")
    return s if len(s) >= 3 else None


def load_program_trials(con) -> pd.DataFrame:
    """One row per (trial, sponsor, drug): the input for everything below."""
    df = con.execute("""
        SELECT s.nct_id, s.sponsor_canon, s.sponsor_class, s.max_phase, s.start_date, s.status, i.intervention_raw
        FROM silver.studies s JOIN silver.study_interventions i USING (nct_id)
        WHERE s.max_phase BETWEEN 1 AND 4 AND i.intervention_type IN ('DRUG', 'BIOLOGICAL')
    """).fetchdf()
    df["drug"] = df.intervention_raw.map(clean_drug)
    df = df.dropna(subset=["drug", "sponsor_canon"]).drop(columns="intervention_raw")
    df["sponsor_group"] = df.sponsor_class.map(lambda c: "Industry" if c == "INDUSTRY" else "Non-industry")
    df["start_date"] = pd.to_datetime(df.start_date)
    return df.drop_duplicates(["nct_id", "sponsor_canon", "drug"]).reset_index(drop=True)


def asof_date(con) -> pd.Timestamp:
    """Date of the latest download: 'now' for the censoring rule."""
    return pd.Timestamp(con.execute("SELECT max(fetched_at) FROM bronze.raw_studies").fetchone()[0]).normalize()


def cohorts(pt: pd.DataFrame) -> pd.DataFrame:
    """One row per (program, phase k in 1..3): t_k, first advance date, whether still active."""
    rows = []
    for (sponsor, drug, group), g in pt.groupby(["sponsor_canon", "drug", "sponsor_group"], sort=False):
        for k in TRANSITIONS:
            gk = g[(g.max_phase == k) & g.start_date.notna()]
            if gk.empty:
                continue
            t_k = gk.start_date.min()
            up = g[(g.max_phase > k) & (g.start_date >= t_k)]
            rows.append({
                "sponsor_canon": sponsor, "drug": drug, "sponsor_group": group, "k": k, "t_k": t_k,
                "adv_date": up.start_date.min() if not up.empty else pd.NaT,
                "active": bool(g[g.max_phase >= k].status.isin(ACTIVE).any()),
            })
    return pd.DataFrame(rows)


def thresholds(c: pd.DataFrame, pct: float | str) -> dict[int, float]:
    """Stall threshold in months per transition, from the gaps of programs that advanced (pooled over groups)."""
    out = {}
    for k in TRANSITIONS:
        gaps = c[(c.k == k) & c.adv_date.notna()]
        gaps = (gaps.adv_date - gaps.t_k).dt.days / 30.4375
        out[k] = float("nan") if gaps.empty else float(gaps.max() if pct == "max" else gaps.quantile(pct))
    return out


def classify(c: pd.DataFrame, asof: pd.Timestamp, pct: float | str = 0.9) -> tuple[pd.DataFrame, dict[int, float]]:
    """Adds gap_months, months_since and outcome to the cohort table; returns it with the thresholds used."""
    thr = thresholds(c, pct)
    c = c.copy()
    c["gap_months"] = (c.adv_date - c.t_k).dt.days / 30.4375
    c["months_since"] = (asof - c.t_k).dt.days / 30.4375

    def outcome(r):
        if pd.notna(r.adv_date):
            return "Advanced"
        if r.active:
            return "Still active"
        t = thr[r.k]
        return "Stalled" if pd.notna(t) and r.months_since > t else "Too early to tell"

    c["outcome"] = c.apply(outcome, axis=1) if len(c) else pd.Series(dtype=str)
    c["transition"] = c.k.map(TRANSITIONS)
    return c, thr


def summary(c: pd.DataFrame) -> pd.DataFrame:
    """Per transition and sponsor group: cohort size, % by outcome, mean and median gap among advanced programs."""
    rows = []
    for (tr, grp), g in c.groupby(["transition", "sponsor_group"]):
        r = {"Transition": tr, "Sponsor type": grp, "Programs": len(g)}
        for o in OUTCOMES:
            r[f"% {o}"] = round(100 * (g.outcome == o).mean(), 1)
        gaps = g.gap_months.dropna()
        r["Median months"] = round(gaps.median(), 1) if len(gaps) else None
        r["Mean months"] = round(gaps.mean(), 1) if len(gaps) else None
        r["Advanced (n)"] = len(gaps)
        rows.append(r)
    return pd.DataFrame(rows)


def funnel(pt: pd.DataFrame) -> pd.DataFrame:
    """Of the programs with a phase 1 trial, the share that later reached a trial of phase >= 2, >= 3, >= 4."""
    rows = []
    for (sponsor, drug, group), g in pt.groupby(["sponsor_canon", "drug", "sponsor_group"], sort=False):
        g1 = g[(g.max_phase == 1) & g.start_date.notna()]
        if g1.empty:
            continue
        t1 = g1.start_date.min()
        later = g[g.start_date >= t1]
        rows.append({"sponsor_group": group, **{f"ge{p}": bool((later.max_phase >= p).any()) for p in (2, 3, 4)}})
    f = pd.DataFrame(rows)
    if f.empty:
        return pd.DataFrame(columns=["Sponsor type", "Reached", "% of phase 1 programs", "Programs"])
    out = []
    for grp, g in f.groupby("sponsor_group"):
        for p in (2, 3, 4):
            out.append({"Sponsor type": grp, "Reached": f"Phase ≥ {p}",
                        "% of phase 1 programs": round(100 * g[f"ge{p}"].mean(), 1), "Programs": len(g)})
    return pd.DataFrame(out)