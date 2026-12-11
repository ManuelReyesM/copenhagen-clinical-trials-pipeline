"""BRONZE: download raw study JSON and store it untouched, with load metadata."""
import json
import time
import uuid
from datetime import datetime, timezone

import duckdb
import requests

from . import audit, config


def fetch_pages(session: requests.Session):
    """Yield studies page by page, following the cursor token."""
    params = {
        "query.locn": config.QUERY_LOCATION,
        "pageSize": config.PAGE_SIZE,
        "format": "json",
    }
    if config.FIELDS:
        params["fields"] = config.FIELDS
    seen = 0
    while seen < config.MAX_STUDIES:
        for attempt in range(3):
            resp = session.get(config.API_URL, params=params, timeout=30)
            if resp.status_code == 200:
                break
            time.sleep(2 ** attempt)
        else:
            resp.raise_for_status()
        data = resp.json()
        studies = data.get("studies", [])
        yield from studies
        seen += len(studies)
        token = data.get("nextPageToken")
        if not token or not studies:
            return
        params["pageToken"] = token


def run(con: duckdb.DuckDBPyConnection, run_id: str) -> int:
    con.execute("CREATE SCHEMA IF NOT EXISTS bronze")
    con.execute("""
        CREATE TABLE IF NOT EXISTS bronze.raw_studies (
            run_id VARCHAR, fetched_at TIMESTAMP, nct_id VARCHAR, payload VARCHAR
        )""")
    now = datetime.now(timezone.utc)
    started = now
    rows = []
    with requests.Session() as s:
        for study in fetch_pages(s):
            nct = study["protocolSection"]["identificationModule"]["nctId"]
            rows.append((run_id, now, nct, json.dumps(study)))
    if rows:
        con.executemany("INSERT INTO bronze.raw_studies VALUES (?, ?, ?, ?)", rows)
    audit.log(con, run_id, "bronze", started, rows_in=len(rows), rows_out=len(rows))
    return len(rows)


if __name__ == "__main__":
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.DB_PATH))
    print("loaded", run(con, str(uuid.uuid4())), "studies into bronze")