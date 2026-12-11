# How the data was interpreted

Every number in the dashboard depends on these decisions. They are choices, not facts of the registry.

## Scope
- Source: ClinicalTrials.gov API v2, downloaded with `query.locn=Denmark` (a text match on country, state, city or facility).
- A trial is **in scope** if it has at least one Danish site in the Copenhagen area (city list in `config.COPENHAGEN_AREA`).
  Its other Danish sites are kept so the map can show the whole trial; sites abroad are dropped.
- Trials with no sponsor, no ID or no Copenhagen-area site are rejected and logged in `silver.rejected`.

## Groups
- **Industry** = sponsor class INDUSTRY. **Non-industry** = everything else (hospitals, universities, networks, public bodies,
  individuals). Not called "academic": it also includes government and non-profit sponsors.

## Phase
- A trial's phase is its **highest registered phase**: Phase 1/2 counts as 2, Phase 2/3 as 3, Early Phase 1 as 1.
- Trials with no phase (observational, device, behavioural studies) have no phase and are left out of phase analyses.

## Dates and status
- A start date with only year-month is set to the 1st of the month (`start_date_precision = 'month'`).
- Status UNKNOWN means the registry has not been updated for years. It is **not** a failure and not "ongoing"; analyses can exclude it.

## Names
- Names are lowercased, accents removed (ø→o, æ→ae, å→aa), legal suffixes dropped.
- `aliases.py` maps variants to one canonical name. Order matters: hospitals and universities first, then
  placeholder names used by sponsors ("Novartis Investigative Site": the real hospital is unknown), then companies.
- Sites with no name are shown as "(facility not stated)", never as a hospital.

## Programs and progression (approximation)
- A program = sponsor + drug (DRUG or BIOLOGICAL interventions). Doses, formulations and generic arms (placebo,
  standard of care...) are removed from the drug name.
- A program **advanced** from phase k if a trial of a higher phase started on or after its first phase-k trial.
- **Stalled** = not advanced, no active trial, and more time since its first phase-k trial than the stall threshold.
  The threshold is a percentile (P75 / P90 / P95) or the maximum of the waiting times of programs that did advance.
  **Too early to tell** = not advanced and younger than the threshold (right-censored).
- Limits: only Copenhagen-visible trials; waiting times come only from programs that advanced (biased short);
  drug names are free text; for non-industry sponsors "same hospital, same drug" is a weak proxy for a program.

## Integrity checks
- `src/pipeline/checks.py` runs after every pipeline run (orphan rows, duplicates, bronze/silver reconciliation,
  odd dates, missing names and coordinates). Results are in `audit.check_results` and in the dashboard.