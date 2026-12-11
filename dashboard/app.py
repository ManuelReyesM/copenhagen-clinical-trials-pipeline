"""Dashboard. Run from the project folder:  python -m streamlit run dashboard/app.py"""
import sys
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

DB = Path(__file__).resolve().parents[1] / "data" / "ctgov_dk.duckdb"
COLORS = {"Industry": "#1f77b4", "Non-industry": "#e8710a"}
PHASES = {1: "Phase 1", 2: "Phase 2", 3: "Phase 3", 4: "Phase 4"}
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.pipeline import programs as pg  # noqa: E402

st.set_page_config(page_title="Clinical trials in Copenhagen", layout="wide")


@st.cache_data
def q(sql: str) -> pd.DataFrame:
    con = duckdb.connect(str(DB), read_only=True)
    try:
        return con.execute(sql).fetchdf()
    finally:
        con.close()


st.title("Clinical trials with Copenhagen-area sites")
st.caption("Source: ClinicalTrials.gov API v2. Medallion pipeline (bronze → silver → gold) in DuckDB. "
           "Industry = sponsor class INDUSTRY; Non-industry = hospitals, universities, networks and public bodies.")

@st.cache_data
def load_programs():
    con = duckdb.connect(str(DB), read_only=True)
    try:
        pt = pg.load_program_trials(con)
        return pt, pg.cohorts(pt), pg.asof_date(con)
    finally:
        con.close()


trials = q("SELECT * FROM gold.trials")
yr_min, yr_max = int(trials.start_year.min()), int(trials.start_year.max())
with st.sidebar:
    st.header("Filters")
    years = st.slider("Start year", yr_min, yr_max, (2005, yr_max))
    groups = st.multiselect("Sponsor type", ["Industry", "Non-industry"], ["Industry", "Non-industry"])
    drug_only = st.checkbox("Only trials with a phase (1-4)", True)
    hide_unknown = st.checkbox("Exclude UNKNOWN status", False)
    st.caption("The map has its own phase and sponsor-type selectors; it uses the year and UNKNOWN filters above.")

f = trials[trials.sponsor_group.isin(groups)]
f = f[(f.start_year.isna()) | f.start_year.between(*years)]
if drug_only:
    f = f[f.max_phase.notna()]
if hide_unknown:
    f = f[f.status != "UNKNOWN"]

t1, t2, tp, t3, t4, t5, t6 = st.tabs(
    ["Overview", "Phases", "Progression", "Sites & sponsors", "Map", "Data quality", "Free SQL"])

with t1:
    c = st.columns(4)
    c[0].metric("Trials", f"{len(f):,}")
    c[1].metric("Distinct sponsors", f"{f.sponsor_canon.nunique():,}")
    c[2].metric("% industry", f"{100 * (f.sponsor_group == 'Industry').mean():.0f}%" if len(f) else "-")
    c[3].metric("% UNKNOWN status", f"{100 * (f.status == 'UNKNOWN').mean():.1f}%" if len(f) else "-")
    by = f.groupby(["start_year", "sponsor_group"]).size().reset_index(name="Trials")
    st.plotly_chart(px.bar(by, x="start_year", y="Trials", color="sponsor_group", color_discrete_map=COLORS,
                           title="Trials by start year",
                           labels={"start_year": "Start year", "sponsor_group": "Sponsor type"}),
                    use_container_width=True)

with t2:
    ph = f.groupby(["sponsor_group", "max_phase"]).size().reset_index(name="n")
    ph["% of group"] = 100 * ph.n / ph.groupby("sponsor_group").n.transform("sum")
    ph["Phase"] = ph.max_phase.map(PHASES)
    st.plotly_chart(px.bar(ph, x="Phase", y="% of group", color="sponsor_group", barmode="group",
                           color_discrete_map=COLORS, title="Trials by highest phase (% within each sponsor type)",
                           labels={"sponsor_group": "Sponsor type"}), use_container_width=True)
    st.warning("This is the distribution of trials by phase, NOT the probability of advancing to the next phase. "
               "That needs the program-level analysis (Level 2) with censoring.")
    stt = f[f.max_phase.between(1, 3)].groupby(["sponsor_group", "status"]).size().reset_index(name="Trials")
    st.plotly_chart(px.bar(stt, x="status", y="Trials", color="sponsor_group", barmode="group",
                           color_discrete_map=COLORS, title="Status of phase 1-3 trials",
                           labels={"status": "Status", "sponsor_group": "Sponsor type"}), use_container_width=True)

with tp:
    st.subheader("How far do drug programs get, and how long do they take?")
    st.caption("Program = sponsor + drug (DRUG/BIOLOGICAL interventions). Cohort for a phase = programs with a trial in that "
               "phase; 'advanced' = a later-phase trial started afterwards. Each transition is shown for industry and "
               "non-industry separately.")
    pt, coh, asof = load_programs()
    if coh.empty:
        st.info("Not enough program data yet.")
    else:
        opt = st.radio("Stall threshold = this point of the observed waiting times of programs that DID advance",
                       ["P75", "P90", "P95", "Maximum"], index=1, horizontal=True)
        pct = {"P75": 0.75, "P90": 0.9, "P95": 0.95, "Maximum": "max"}[opt]
        res, thr = pg.classify(coh, asof, pct)
        st.write("**Stall threshold (months without advancing):** " +
                 " · ".join(f"{pg.TRANSITIONS[k]}: {thr[k]:.0f}" if thr[k] == thr[k] else f"{pg.TRANSITIONS[k]}: n/a"
                            for k in pg.TRANSITIONS) + f"  (data as of {asof.date()})")
        st.caption("A program is *stalled* if it did not advance, has no active trial, and started its phase longer ago "
                   "than the threshold. Programs not advanced but younger than the threshold are *too early to tell* "
                   "(right-censored), and programs with a recruiting/active trial are *still active*.")
        summ = pg.summary(res)
        long = res.groupby(["transition", "sponsor_group", "outcome"]).size().reset_index(name="n")
        long["% of programs"] = 100 * long.n / long.groupby(["transition", "sponsor_group"]).n.transform("sum")
        fig = px.bar(long, x="sponsor_group", y="% of programs", color="outcome", facet_col="transition",
                     category_orders={"outcome": pg.OUTCOMES, "transition": list(pg.TRANSITIONS.values())},
                     color_discrete_map={"Advanced": "#2ca02c", "Still active": "#1f77b4", "Stalled": "#d62728",
                                         "Too early to tell": "#bbbbbb"},
                     labels={"sponsor_group": "", "outcome": "Outcome"}, title="What happened to programs, by phase")
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        st.plotly_chart(fig, use_container_width=True)
        st.subheader("Summary table")
        st.dataframe(summ, use_container_width=True, hide_index=True)

        a1, a2 = st.columns(2)
        fn = pg.funnel(pt)
        if not fn.empty:
            a1.plotly_chart(px.bar(fn, x="Reached", y="% of phase 1 programs", color="Sponsor type", barmode="group",
                                   color_discrete_map=COLORS, text="% of phase 1 programs",
                                   title="Of programs with a phase 1 trial, % that later reached…"),
                            use_container_width=True)
        gaps = res[res.gap_months.notna()]
        if not gaps.empty:
            a2.plotly_chart(px.box(gaps, x="transition", y="gap_months", color="sponsor_group", points="all",
                                   color_discrete_map=COLORS, labels={"gap_months": "Months", "transition": "",
                                                                      "sponsor_group": "Sponsor type"},
                                   title="Months between first trial of a phase and first trial of a later phase"),
                            use_container_width=True)
        st.warning(
            "Read with care: (1) we only see trials with a Copenhagen-area site, so a program may advance abroad and look "
            "stalled here; (2) waiting times come only from programs that advanced, so they are biased short; "
            "(3) programs are matched by sponsor + drug name text, which is noisy; for non-industry sponsors it mostly means "
            "'same hospital, same drug'; (4) small cohorts (phase 1) give wide uncertainty: check the Programs column; "
            "(5) Phase 3 → 4 is post-marketing, not a development failure.")

with t3:
    a, b = st.columns(2)
    sites_top = q("SELECT * FROM gold.q3_top_sites_unified LIMIT 20")
    a.plotly_chart(px.bar(sites_top.iloc[::-1], x="n_trials", y="facility_canon", orientation="h",
                          title="Top sites (unified names)", labels={"n_trials": "Trials", "facility_canon": ""}),
                   use_container_width=True)
    sp = f.groupby(["sponsor_canon", "sponsor_group"]).size().reset_index(name="Trials").nlargest(20, "Trials")
    b.plotly_chart(px.bar(sp.iloc[::-1], x="Trials", y="sponsor_canon", color="sponsor_group", orientation="h",
                          color_discrete_map=COLORS, title="Top sponsors",
                          labels={"sponsor_canon": "", "sponsor_group": "Sponsor type"}),
                   use_container_width=True)

with t4:
    st.caption("Danish sites of the trials in scope (at least one Copenhagen-area site). "
               "A trial's phase is its highest phase (a Phase 1/2 trial counts as Phase 2).")
    sites = q("SELECT nct_id, lat, lon, city, is_copenhagen_area FROM silver.study_sites")
    st.caption(f"Sites without coordinates: {int(sites.lat.isna().sum())} of {len(sites)} (not shown on the map).")

    c1, c2, c3 = st.columns([2, 2, 1])
    sel = c1.multiselect("Phases", list(PHASES), default=[1, 2, 3], format_func=PHASES.get)
    sponsor_sel = c2.radio("Sponsor type", ["Both", "Industry", "Non-industry"], horizontal=True)
    only_cph = c3.checkbox("Copenhagen area only", False)

    base = trials[trials.start_year.isna() | trials.start_year.between(*years)]
    if hide_unknown:
        base = base[base.status != "UNKNOWN"]
    if sponsor_sel != "Both":
        base = base[base.sponsor_group == sponsor_sel]
    base = base[base.max_phase.isin(sel)][["nct_id", "max_phase", "sponsor_group"]]

    k = st.columns(len(sel) + 1)
    k[0].metric("Trials selected", f"{base.nct_id.nunique():,}")
    for i, ph in enumerate(sel):
        k[i + 1].metric(PHASES[ph], f"{(base.max_phase == ph).sum():,}")

    m = sites.dropna(subset=["lat", "lon"]).merge(base, on="nct_id")
    if only_cph:
        m = m[m.is_copenhagen_area]
    if m.empty:
        st.info("No trials match this combination of filters.")
    else:
        m["lat"], m["lon"] = m.lat.round(3), m.lon.round(3)
        g = m.groupby(["lat", "lon", "sponsor_group"]).agg(
            City=("city", "first"), Trials=("nct_id", "nunique"),
            **{PHASES[p]: ("max_phase", lambda x, p=p: int((x == p).sum())) for p in sel},
        ).reset_index().rename(columns={"sponsor_group": "Sponsor type"})
        # plotly >= 6 renamed scatter_mapbox to scatter_map (and mapbox_style to map_style)
        new_api = hasattr(px, "scatter_map")
        scatter = px.scatter_map if new_api else px.scatter_mapbox
        style_arg = {"map_style" if new_api else "mapbox_style": "open-street-map"}
        fig = scatter(g, lat="lat", lon="lon", size="Trials", size_max=35, color="Sponsor type",
                      color_discrete_map=COLORS, opacity=0.65, hover_name="City",
                      hover_data={"lat": False, "lon": False, "Trials": True, **{PHASES[p]: True for p in sel}},
                      zoom=9 if only_cph else 6.5,
                      center={"lat": 55.7, "lon": 12.5} if only_cph else {"lat": 56.0, "lon": 10.5},
                      height=650, **style_arg)
        fig.update_layout(legend=dict(title="Sponsor type", orientation="h", yanchor="bottom", y=1.0, x=0),
                          margin=dict(l=0, r=0, t=50, b=0))
        st.markdown("**Trials by location** (bubble size = number of trials)")
        st.plotly_chart(fig, use_container_width=True)
        top = g.sort_values("Trials", ascending=False).drop(columns=["lat", "lon"]).head(25)
        st.subheader("Top locations in the selection")
        st.dataframe(top, use_container_width=True)

with t5:
    st.subheader("Integrity checks (last run)")
    st.caption("Run automatically after every pipeline run. FAIL = pipeline bug (must be 0), WARN = suspicious data kept "
               "and reported, INFO = figure to be aware of.")
    try:
        chk = q("SELECT check_name, kind, description, value, status FROM audit.check_results "
                "WHERE run_id = (SELECT run_id FROM audit.check_results ORDER BY checked_at DESC LIMIT 1)")
        icon = {"PASS": "✅ PASS", "WARN": "⚠️ WARN", "FAIL": "❌ FAIL", "INFO": "ℹ️ INFO", "ERROR": "❌ ERROR"}
        chk["status"] = chk.status.map(icon)
        st.dataframe(chk.rename(columns={"check_name": "Check", "kind": "Type", "description": "What it tests",
                                         "value": "Value", "status": "Status"}),
                     use_container_width=True, hide_index=True)
    except Exception:
        st.info("No integrity checks stored yet. Run: python -m src.pipeline.run")
    st.subheader("Data-quality rules applied")
    st.dataframe(q("SELECT rule, action, count(*) AS n FROM silver.rejected GROUP BY 1, 2 ORDER BY n DESC"),
                 use_container_width=True)
    st.subheader("Sample of affected records")
    st.dataframe(q("SELECT * FROM silver.rejected LIMIT 200"), use_container_width=True)
    st.subheader("Pipeline runs")
    st.dataframe(q("SELECT * FROM audit.pipeline_runs ORDER BY 1 DESC"), use_container_width=True)

TABLE_DOCS = {
    "silver.studies": "One row per trial in scope (cleaned). Start here for anything about trials.",
    "silver.study_sites": "One row per Danish site of each trial (facility, city, coordinates). Join to studies on nct_id.",
    "silver.study_interventions": "One row per intervention of each trial (drug, biological, device...). Join on nct_id.",
    "silver.rejected": "Data-quality log: records rejected, flagged or fixed, with the rule that fired.",
    "gold.trials": "silver.studies plus sponsor_group (Industry / Non-industry) and start_year. Best table for analysis.",
    "gold.q1_trials_by_year_group_phase": "Ready-made: trials per start year, sponsor group and phase.",
    "gold.q2_phase_share_by_group": "Ready-made: % of each phase within industry and non-industry.",
    "gold.q3_top_sites_unified": "Ready-made: sites ranked by number of trials, with unified names.",
    "gold.q3_top_sites_raw": "Ready-made: sites ranked by number of trials, raw names (before unification).",
    "gold.q4_status_by_group": "Ready-made: trial status counts for phase 1-3, by sponsor group.",
    "gold.site_map": "Ready-made: one row per map location with trial counts by sponsor group.",
    "audit.pipeline_runs": "One row per pipeline run: rows in, out and rejected.",
}
COLUMN_DOCS = {
    "nct_id": "ClinicalTrials.gov trial ID (e.g. NCT01234567). Key to join tables.",
    "status": "Trial status: COMPLETED, RECRUITING, TERMINATED, UNKNOWN (stale registry), ...",
    "start_date": "Trial start date (month-only dates are set to the 1st).",
    "start_date_precision": "'day' or 'month': how precise the registered start date was.",
    "phases_raw": "Registered phases, e.g. PHASE1,PHASE2.",
    "max_phase": "Highest phase of the trial (1-4); Phase 1/2 counts as 2. NULL if no drug phase.",
    "sponsor_raw": "Sponsor name as registered.",
    "sponsor_norm": "Sponsor name lowercased, accents and legal suffixes removed.",
    "sponsor_canon": "Sponsor after the alias table (e.g. all Rigshospitalet variants unified).",
    "sponsor_class": "Registry class: INDUSTRY, OTHER, NETWORK, OTHER_GOV, NIH, INDIV, FED.",
    "sponsor_group": "Industry (class INDUSTRY) or Non-industry (everything else).",
    "start_year": "Year of start_date.",
    "enrollment": "Planned or actual number of participants.",
    "facility_raw": "Site name as registered (often includes department).",
    "facility_canon": "Site after the alias table (e.g. Rigshospitalet). NULL if no name registered.",
    "city": "City of the site as registered.",
    "is_copenhagen_area": "TRUE if the city is in the Copenhagen-area list.",
    "lat": "Latitude of the site (NULL if not geocoded).",
    "lon": "Longitude of the site (NULL if not geocoded).",
    "intervention_raw": "Intervention name as registered (free text).",
    "intervention_type": "DRUG, BIOLOGICAL, DEVICE, PROCEDURE, BEHAVIORAL, ...",
    "rule": "Data-quality rule that fired (e.g. missing_sponsor).",
    "action": "reject (record dropped), flag (kept, marked) or fixed (corrected automatically).",
    "n_trials": "Number of distinct trials.",
}
EXAMPLES = {
    "Trials per phase and sponsor group":
        "SELECT sponsor_group, max_phase, count(*) AS n FROM gold.trials WHERE max_phase IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2",
    "Top 15 sponsors": "SELECT sponsor_canon, sponsor_group, count(*) AS n FROM gold.trials GROUP BY 1, 2 ORDER BY n DESC LIMIT 15",
    "Phase 3 trials by industry sponsors since 2020":
        "SELECT nct_id, title, sponsor_canon, start_date FROM gold.trials WHERE sponsor_group = 'Industry' AND max_phase = 3 AND start_year >= 2020 ORDER BY start_date",
    "Most common drugs in phase 1": "SELECT i.intervention_raw, count(DISTINCT s.nct_id) AS n FROM silver.study_interventions i JOIN silver.studies s USING (nct_id) WHERE s.max_phase = 1 AND i.intervention_type = 'DRUG' GROUP BY 1 ORDER BY n DESC LIMIT 20",
    "Trials per Copenhagen-area site": "SELECT coalesce(facility_canon, '(not stated)') AS site, count(DISTINCT nct_id) AS n FROM silver.study_sites WHERE is_copenhagen_area GROUP BY 1 ORDER BY n DESC LIMIT 20",
    "Data-quality issues": "SELECT rule, action, count(*) AS n FROM silver.rejected GROUP BY 1, 2 ORDER BY n DESC",
}


@st.cache_data
def schema_overview():
    cols = q("SELECT table_schema || '.' || table_name AS tbl, column_name, data_type, ordinal_position "
             "FROM information_schema.columns WHERE table_schema IN ('silver','gold','audit') "
             "ORDER BY table_schema DESC, table_name, ordinal_position")
    counts = {t: int(q(f"SELECT count(*) AS n FROM {t}").n[0]) for t in cols.tbl.unique()}
    return cols, counts


with t6:
    left, right = st.columns([1, 1.4])
    with left:
        st.subheader("Dataset map")
        st.caption("Layers: silver = cleaned tables, gold = ready-made views, audit = pipeline log. "
                   "Raw JSON (bronze) is not listed. Join tables with `nct_id`.")
        cols, counts = schema_overview()
        for tbl, g in cols.groupby("tbl", sort=False):
            with st.expander(f"{tbl}  ·  {counts[tbl]:,} rows"):
                st.caption(TABLE_DOCS.get(tbl, ""))
                d = g[["column_name", "data_type"]].rename(columns={"column_name": "Column", "data_type": "Type"})
                d["Meaning"] = d.Column.map(COLUMN_DOCS).fillna("")
                st.dataframe(d, hide_index=True, use_container_width=True)
                if st.button("Preview 5 rows", key=f"prev_{tbl}"):
                    st.dataframe(q(f"SELECT * FROM {tbl} LIMIT 5"), use_container_width=True)
    with right:
        st.subheader("Query")
        ex = st.selectbox("Example queries", list(EXAMPLES))
        st.button("Load example", on_click=lambda: st.session_state.update(sql=EXAMPLES[ex]))
        st.session_state.setdefault("sql", EXAMPLES["Trials per phase and sponsor group"])
        sql = st.text_area("SQL (read-only, DuckDB syntax)", key="sql", height=150)
        if st.button("Run", type="primary"):
            try:
                st.dataframe(q(sql), use_container_width=True)
            except Exception as e:
                st.error(e)
