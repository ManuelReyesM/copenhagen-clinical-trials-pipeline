# Data quality report

Studies read from bronze: 12,918. Kept in silver: 7,830. Rejected: 5,088.

| Rule | Action | Trials affected | % of studies read |
|---|---|---|---|
| no_copenhagen_site | reject | 5,088 | 39.4 |
| unknown_status | flag | 1,606 | 12.4 |
| duplicate_site | fixed | 62 | 0.5 |
| missing_start_date | flag | 44 | 0.3 |

## Name unification (Copenhagen-area sites)
Distinct raw facility names: 3,549 -> after the alias table: 992.

Most variants merged into one name:

- Rigshospitalet: 753 raw variants
- Herlev and Gentofte Hospital: 543 raw variants
- Sponsor placeholder site (hospital not named): 285 raw variants
- Bispebjerg and Frederiksberg Hospital: 279 raw variants
- Hvidovre Hospital: 247 raw variants
