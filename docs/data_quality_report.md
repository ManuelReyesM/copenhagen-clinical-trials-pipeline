# Data quality report

Studies read from bronze: 12,918. Kept in silver: 7,830. Rejected: 5,088.

| Rule | Action | Trials affected | % of studies read |
|---|---|---|---|
| no_copenhagen_site | reject | 5,088 | 39.4 |
| unknown_status | flag | 1,606 | 12.4 |
| duplicate_site | fixed | 62 | 0.5 |
| missing_start_date | flag | 44 | 0.3 |

## Name unification (Copenhagen-area sites)
Distinct raw facility names: 3,549 -> after the alias table: 988.

Most variants merged into one name:

- Rigshospitalet: 753 raw variants
- Herlev and Gentofte Hospital: 543 raw variants
- Sponsor placeholder site (hospital not named): 285 raw variants
- Bispebjerg and Frederiksberg Hospital: 283 raw variants
- Hvidovre Hospital: 247 raw variants

## Integrity checks (last run)

| Check | Status | Value | What it tests |
|---|---|---|---|
| orphan_sites | PASS | 0 | Sites whose trial is not in silver.studies |
| orphan_interventions | PASS | 0 | Interventions whose trial is not in silver.studies |
| duplicate_trials | PASS | 0 | Trial IDs that appear more than once in silver.studies |
| duplicate_sites | PASS | 0 | Same site repeated inside one trial (the quality rule should have removed them) |
| row_reconciliation | PASS | 0 | Trials downloaded (bronze) minus trials kept (silver) minus trials rejected: must balance |
| invalid_phase | PASS | 0 | Trials with a max_phase outside 1-4 |
| negative_enrollment | PASS | 0 | Trials with a negative enrollment |
| odd_start_dates | WARN | 4 | Trials starting before 1990 or more than 5 years in the future |
| sites_without_name_pct | INFO | 4.9 | % of Danish sites with no facility name |
| sites_without_coords_pct | INFO | 4.5 | % of Danish sites with no coordinates (not shown on the map) |
| unknown_status_pct | INFO | 10.9 | % of trials whose status is UNKNOWN (registry not updated for years) |
| name_groups_to_review | INFO | 94 | Groups of unmapped site names that share their first three words (possible spelling variants of one site): review |
