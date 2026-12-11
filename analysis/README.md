# Analysis plan (write results here as you go)

## Unit of analysis
- Trial level: one row per trial (silver.studies), sites counted separately.
- Program level (approximation): sponsor_norm + intervention_norm.

## Group definition
INDUSTRY = sponsor_class INDUSTRY. Everything else = "non-industry" (hospitals, universities, foundations, public bodies).
Do not call it "academic": the class mixes several kinds of organisation.

## Level 1: trial landscape
- Trials per start year by group and max_phase; share by phase.
- Concentration of sites: share of the top 5/10 sites, before and after name unification.

## Level 2: programs
- Max phase reached per program; number of trials per phase before the next phase.
- Declare: visible only through Copenhagen sites; drug names vary; combined phases counted at the highest.

## Level 3 (future work unless the data allow it)
- Time from first start date in phase N to first start date in phase N+1 with Kaplan-Meier (censoring: programs
  that have not had time to advance are not failures). Needs enough programs with 2+ phases.

## Findings (fill with real numbers)
1.
2.
3.
