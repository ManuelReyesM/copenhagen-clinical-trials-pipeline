import sys
from pathlib import Path
import duckdb

db = Path(__file__).resolve().parents[1] / "data" / "ctgov_dk.duckdb"
if len(sys.argv) < 2:
    sys.exit('Uso: python scripts/query.py "SELECT ..."')
con = duckdb.connect(str(db), read_only=True)
print(con.execute(sys.argv[1]).fetchdf().to_string())