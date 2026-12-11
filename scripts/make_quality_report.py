"""Writes docs/data_quality_report.md from the last pipeline run. Usage: python scripts/make_quality_report.py"""
from pathlib import Path

import duckdb

root = Path(__file__).resolve().parents[1]
con = duckdb.connect(str(root / "data" / "ctgov_dk.duckdb"), read_only=True)
n_in, n_out, n_rej = con.execute(
    "SELECT rows_in, rows_out, rows_rejected FROM audit.pipeline_runs WHERE layer='silver' ORDER BY finished_at DESC LIMIT 1"
).fetchone()
rules = con.execute("SELECT rule, action, count(DISTINCT nct_id) FROM silver.rejected GROUP BY 1, 2 ORDER BY 3 DESC").fetchall()
raw, canon = con.execute("SELECT count(DISTINCT facility_raw), count(DISTINCT facility_canon) FROM silver.study_sites WHERE is_copenhagen_area").fetchone()
top = con.execute("SELECT facility_canon, count(DISTINCT facility_raw) v FROM silver.study_sites WHERE is_copenhagen_area AND facility_canon IS NOT NULL GROUP BY 1 ORDER BY v DESC LIMIT 5").fetchall()

lines = ["# Data quality report", "", f"Studies read from bronze: {n_in:,}. Kept in silver: {n_out:,}. Rejected: {n_rej:,}.", "",
         "| Rule | Action | Trials affected | % of studies read |", "|---|---|---|---|"]
lines += [f"| {r} | {a} | {n:,} | {100 * n / n_in:.1f} |" for r, a, n in rules]
lines += ["", "## Name unification (Copenhagen-area sites)",
          f"Distinct raw facility names: {raw:,} -> after the alias table: {canon:,}.", "",
          "Most variants merged into one name:", ""] + [f"- {name}: {v:,} raw variants" for name, v in top]
try:
    chk = con.execute("SELECT check_name, status, value, description FROM audit.check_results WHERE run_id = "
                      "(SELECT run_id FROM audit.check_results ORDER BY checked_at DESC LIMIT 1)").fetchall()
    lines += ["", "## Integrity checks (last run)", "", "| Check | Status | Value | What it tests |", "|---|---|---|---|"]
    lines += [f"| {n} | {st} | {v:g} | {d} |" for n, st, v, d in chk]
except duckdb.Error:
    pass
(root / "docs" / "data_quality_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("written docs/data_quality_report.md")
