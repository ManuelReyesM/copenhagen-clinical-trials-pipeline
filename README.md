# ctgov-dk-pipeline

Small medallion-style data pipeline (bronze -> silver -> gold) on public ClinicalTrials.gov data
for trial sites in Copenhagen, with data-quality rules, a rejected-records table and a run audit log.

> Status: working end to end on live data (download, cleaning, quality rules, gold views, dashboard). Findings are being written up in `analysis/README.md`; numbers in `docs/data_quality_report.md` are generated from the last run.

## Why
Life-science data projects spend most of their time on messy entity data: the same hospital or
sponsor written ten ways. This project cleans and unifies those names and reports what was wrong.

## Layers
| Layer | What it holds |
|---|---|
| bronze | raw API JSON, untouched, with run id and load time |
| silver | flattened studies and sites, normalised names, validated; rejected rows in `silver.rejected` |
| gold | answers in `sql/gold.sql` (trial landscape; program-level path analysis as an approximation) |
| audit | rows in / out / rejected per layer per run (`audit.pipeline_runs`) and integrity checks (`audit.check_results`) |

See `docs/data_decisions.md` for how the data was interpreted (scope, groups, phases, names, programs).

## Project structure
- `src/pipeline/`: pipeline code (extract -> transform -> quality; `run.py` runs it all)
- `sql/`: table schema (`schema.sql`) and gold views that answer the questions (`gold.sql`)
- `tests/`: unit tests (`pytest`)
- `analysis/`: analysis plan and findings
- `dashboard/`: Streamlit app
- `docs/`: data quality report
- `data/`: local DuckDB database (not committed)

`.venv/` is the local Python environment created by `python -m venv .venv`; it is not part of the project.

## Question
How are clinical trials in Copenhagen distributed between industry and non-industry sponsors, and how far do development programs get (phase 1, 1-2, 3)? See `analysis/README.md`.

## Run
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m src.pipeline.extract   # download (bronze)
python -m src.pipeline.run       # silver + gold from bronze
pytest
```

## Data quality rules (silver)
| Rule | Action | Why |
|---|---|---|
| missing_sponsor | reject | cannot group by sponsor |
| no_copenhagen_site | reject | the study has no Danish site in the Copenhagen area (the download is Denmark-wide; scope is applied in silver) |
| missing_start_date | flag | kept, excluded from time analysis |
| unknown_status | flag | registry not verified for 2+ years; excluded from failure-rate analysis |
| duplicate_site | fixed | same study + facility + city listed twice |

## Findings
1. Of 3,819 trials with a drug phase, 2,452 (64%) are industry-sponsored and 1,367 (36%) non-industry.
2. Industry trials concentrate in phase 3 (57.2%, against 24.0% for non-industry).
3. Non-industry trials lean towards phase 4, post-marketing research (35.0%, against 5.5% for industry). Phase 1 shares are similar (8.3% and 9.7%).

Note: these are shares of trials by highest phase, not the probability of a drug advancing to the next phase.

## Data quality findings
- Of 12,918 studies returned for Denmark, 7,830 have a site in the Copenhagen area and are kept; 5,088 are rejected.
- In that area, 3,549 raw facility names were reduced to 988. Rigshospitalet alone appeared in 753 variants.
- 10.9% of the kept trials have UNKNOWN status; 4.9% of Danish sites have no name and 4.5% no coordinates.
- All critical integrity checks pass; 4 trials with unusual start dates are kept and reported.
- Open: 94 groups of similar site names still to be reviewed.

Integrity checks: [`src/pipeline/checks.py`](src/pipeline/checks.py)
## Limitations
- The download uses `query.locn=Denmark` (a text match), so non-Danish sites are possible and are filtered in silver. Coordinates come from ClinicalTrials.gov `geoPoint`; some sites have none.
- Phase paths are an approximation: programs are grouped by sponsor + drug name, and only Copenhagen-visible trials are seen.
- Name unification is rule-based (normalisation), not a full entity-resolution system.

Source: ClinicalTrials.gov public API v2 (U.S. National Library of Medicine).
