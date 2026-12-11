"""Run the pipeline. Usage:
    python -m src.pipeline.run            # silver + gold from what is already in bronze
    python -m src.pipeline.run --extract  # download first (replaces nothing: bronze keeps every download)
"""
import argparse
import uuid
from datetime import datetime, timezone

import duckdb

from . import audit, checks, config, extract, transform


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract", action="store_true", help="download from the API first")
    args = ap.parse_args()
    run_id = str(uuid.uuid4())
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)  # data/ is not in git: a clean clone has no such folder
    con = duckdb.connect(str(config.DB_PATH))
    has_bronze = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'bronze'").fetchone()[0]
    if not args.extract and not has_bronze:
        raise SystemExit("No data downloaded yet. Run first:  python -m src.pipeline.run --extract")
    if args.extract:
        print("bronze:", extract.run(con, run_id), "studies downloaded")
    print("silver:", transform.run(con, run_id))
    started = datetime.now(timezone.utc)
    con.execute((config.ROOT / "sql" / "gold.sql").read_text(encoding="utf-8"))
    n_trials = con.execute("SELECT count(*) FROM gold.trials").fetchone()[0]
    n_views = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'gold'").fetchone()[0]
    audit.log(con, run_id, "gold", started, rows_in=n_trials, rows_out=n_views)  # rows_out = views built
    print(f"gold: {n_views} views over {n_trials} trials")
    results = checks.run(con, run_id)
    for r in results:
        print(f"  [{r['status']:5}] {r['check_name']}: {r['value']:g}")
    if any(r["status"] in ("FAIL", "ERROR") for r in results):
        print("WARNING: at least one integrity check failed; see audit.check_results")
    print(con.execute("SELECT rule, action, count(*) n FROM silver.rejected GROUP BY ALL ORDER BY n DESC").fetchall())


if __name__ == "__main__":
    main()
