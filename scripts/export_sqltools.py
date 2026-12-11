"""Copia la base a formato DuckDB 1.0 para el driver de SQLTools.

El driver (evidence.sqltools-duckdb-driver 1.0.0) usa el motor DuckDB 1.0.0 y no
abre archivos en formato 2.0. La copia es una foto: volver a ejecutar este script
después de cada corrida del pipeline, con la conexión de SQLTools desconectada.
"""

from pathlib import Path

import duckdb

DATA = Path(__file__).resolve().parents[1] / "data"
SOURCE = DATA / "ctgov_dk.duckdb"
TARGET = DATA / "ctgov_dk_sqltools.duckdb"


def main() -> None:
    TARGET.unlink(missing_ok=True)
    con = duckdb.connect()
    con.execute(f"ATTACH '{SOURCE.as_posix()}' AS src (READ_ONLY)")
    con.execute(f"ATTACH '{TARGET.as_posix()}' AS dst (STORAGE_VERSION 'v1.0.0')")
    con.execute("COPY FROM DATABASE src TO dst")
    con.close()
    print(f"Copia creada: {TARGET}")


if __name__ == "__main__":
    main()
