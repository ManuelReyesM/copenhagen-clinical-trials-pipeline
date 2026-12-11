"""Run the pipeline. Usage:
    python -m src.pipeline.run            # silver + gold from what is already in bronze
    python -m src.pipeline.run --extract  # download first (replaces nothing: bronze keeps every download)
"""
import argparse
import uuid

import duckdb

from . import config, extract, transform


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract", action="store_true", help="download from the API first")
    args = ap.parse_args()
    run_id = str(uuid.uuid4())
    con = duckdb.connect(str(config.DB_PATH))
    if args.extract:
        print("bronze:", extract.run(con, run_id), "studies downloaded")
    print("silver:", transform.run(con, run_id))
    con.execute((config.ROOT / "sql" / "gold.sql").read_text())
    print("gold views created")
    print(con.execute("SELECT rule, action, count(*) n FROM silver.rejected GROUP BY ALL ORDER BY n DESC").fetchall())


if __name__ == "__main__":
    main()
