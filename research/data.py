"""Query the captured Parquet tree with DuckDB, without loading it into memory.

Each table directory (data/bbo, data/trades, ...) becomes a DuckDB view of the same name,
so analysis code can write plain SQL ("select ... from bbo where venue = 'binance_spot'")
over days of data on a laptop.
"""

from __future__ import annotations

import os
from pathlib import Path

import duckdb

TABLES = ("bbo", "trades", "depth", "book", "mark", "liquidations", "trades_bybit")


def connect(data_dir: str | Path, memory_limit: str = "4GB") -> tuple[duckdb.DuckDBPyConnection, list[str]]:
    """Open an in-memory DuckDB with one view per captured table. Returns (con, tables found)."""
    data_dir = Path(data_dir)
    con = duckdb.connect()
    memory_limit = os.environ.get("RAVEN_DUCKDB_MEMORY", memory_limit)
    tmp = Path(os.environ.get("RAVEN_DUCKDB_TMP", data_dir.parent / ".duckdb_tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute(f"SET memory_limit = '{memory_limit}'")
    con.execute(f"SET temp_directory = '{tmp.as_posix()}'")       # spill large sorts/windows to disk
    con.execute("SET preserve_insertion_order = false")
    if os.environ.get("RAVEN_DUCKDB_THREADS"):                     # lower it if memory is still short
        con.execute(f"SET threads = {int(os.environ['RAVEN_DUCKDB_THREADS'])}")
    found = []
    for t in TABLES:
        if any((data_dir / t).rglob("*.parquet")):
            glob = (data_dir / t).as_posix() + "/**/*.parquet"
            con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{glob}', union_by_name = true)")
            found.append(t)
    return con, found
