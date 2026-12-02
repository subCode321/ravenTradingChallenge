"""Buffer rows in memory and write them to Parquet part files.

Layout:  <data_dir>/<table>/<venue>/<symbol>/<YYYY-MM-DD>/<HH>/part-<first_ts_local>-<rand>.parquet

* Partitioned by date and hour of ts_local (UTC), so one bad file costs minutes, not a day.
* Each flush writes new, immutable part files. Nothing is ever appended to or rewritten,
  so a crash or power cut can only lose rows still in memory (at most one flush interval).
* Files are written to a .tmp name and then renamed, so a reader never sees half a file.
* Plain directories rather than hive `key=value` names: venue/symbol/date stay as columns
  inside the files, and readers just glob the tree.
"""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from .schemas import SCHEMAS

log = logging.getLogger(__name__)

_HOUR_US = 3_600_000_000

Key = tuple[str, str, str]  # (table, venue, symbol)


class ParquetSink:
    def __init__(self, root: Path, compression: str = "zstd") -> None:
        self.root = Path(root)
        self.compression = compression
        self._buffers: dict[Key, list[dict[str, Any]]] = defaultdict(list)
        self.rows_pending = 0
        self.rows_written = 0
        self.files_written = 0
        self.write_errors = 0
        self._lock = asyncio.Lock()

    def add(self, table: str, row: dict[str, Any]) -> None:
        self._buffers[(table, row["venue"], row["symbol"])].append(row)
        self.rows_pending += 1

    def _take(self) -> dict[Key, list[dict[str, Any]]]:
        batches, self._buffers = self._buffers, defaultdict(list)
        self.rows_pending = 0
        return batches

    def _restore(self, batches: dict[Key, list[dict[str, Any]]]) -> None:
        """Put rows back after a failed write so the next flush retries them."""
        for key, rows in batches.items():
            self._buffers[key][:0] = rows
            self.rows_pending += len(rows)

    def _path_for(self, key: Key, hour_bucket: int, first_ts: int) -> Path:
        table, venue, symbol = key
        dt = datetime.fromtimestamp(hour_bucket * _HOUR_US / 1e6, tz=timezone.utc)
        name = f"part-{first_ts}-{uuid.uuid4().hex[:8]}.parquet"
        return self.root / table / venue / symbol / dt.strftime("%Y-%m-%d") / dt.strftime("%H") / name

    def write_batches(self, batches: dict[Key, list[dict[str, Any]]]) -> int:
        """Synchronous write of everything in `batches`. Returns rows written."""
        written = 0
        for key, rows in batches.items():
            if not rows:
                continue
            by_hour: dict[int, list[dict[str, Any]]] = defaultdict(list)
            for r in rows:
                by_hour[r["ts_local"] // _HOUR_US].append(r)
            schema = SCHEMAS[key[0]]
            for bucket, hour_rows in sorted(by_hour.items()):
                path = self._path_for(key, bucket, hour_rows[0]["ts_local"])
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_name(path.name + ".tmp")
                table = pa.Table.from_pylist(hour_rows, schema=schema)
                pq.write_table(table, tmp, compression=self.compression)
                os.replace(tmp, path)
                written += len(hour_rows)
                self.files_written += 1
        self.rows_written += written
        return written

    async def flush(self) -> int:
        """Write all buffered rows without blocking the event loop."""
        async with self._lock:
            batches = self._take()
            if not batches:
                return 0
            try:
                return await asyncio.to_thread(self.write_batches, batches)
            except Exception:
                self.write_errors += 1
                log.exception("Parquet write failed; keeping %d rows in memory to retry",
                              sum(len(v) for v in batches.values()))
                self._restore(batches)
                return 0

    def flush_sync(self) -> int:
        """Last-chance flush at shutdown (event loop may already be gone)."""
        batches = self._take()
        try:
            return self.write_batches(batches)
        except Exception:
            log.exception("final Parquet write failed")
            return 0
