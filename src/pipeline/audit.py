"""Audit log: one row per layer per run in audit.pipeline_runs."""
from datetime import datetime, timezone


def log(con, run_id: str, layer: str, started: datetime, rows_in: int, rows_out: int, rows_rejected: int = 0):
    con.execute("CREATE SCHEMA IF NOT EXISTS audit")
    con.execute("""CREATE TABLE IF NOT EXISTS audit.pipeline_runs (
        run_id VARCHAR, layer VARCHAR, started_at TIMESTAMP, finished_at TIMESTAMP,
        rows_in BIGINT, rows_out BIGINT, rows_rejected BIGINT)""")
    con.execute("INSERT INTO audit.pipeline_runs VALUES (?,?,?,?,?,?,?)",
                [run_id, layer, started, datetime.now(timezone.utc), rows_in, rows_out, rows_rejected])
