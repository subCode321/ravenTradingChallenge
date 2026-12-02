"""Per-stream message counters, periodic health reports, and an events log.

The events log (logs/events-YYYY-MM-DD.jsonl) records every connect, disconnect, reason,
and a periodic stats snapshot. It is the raw material for the data-quality report
(uptime, gaps, message rates).
"""

from __future__ import annotations

import json
import logging
import shutil
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


class Stats:
    def __init__(self, log_dir: Path, data_dir: Path) -> None:
        self.log_dir = Path(log_dir)
        self.data_dir = Path(data_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self._interval_counts: Counter[str] = Counter()
        self.total_counts: Counter[str] = Counter()
        self.last_seen: dict[str, float] = {}       # stream key -> time.monotonic()
        self.expected: set[str] = set()
        self.parse_errors = 0
        self.reconnects = 0
        self._interval_start = time.monotonic()

    @staticmethod
    def key(venue: str, stream: str) -> str:
        return f"{venue}:{stream}"

    def expect(self, venue: str, stream: str) -> None:
        self.expected.add(self.key(venue, stream))

    def on_message(self, venue: str, stream: str) -> None:
        k = self.key(venue, stream)
        self._interval_counts[k] += 1
        self.total_counts[k] += 1
        self.last_seen[k] = time.monotonic()

    def event(self, kind: str, **fields: Any) -> None:
        now = datetime.now(timezone.utc)
        rec = {"ts_utc": now.isoformat(timespec="milliseconds"), "event": kind, **fields}
        path = self.log_dir / f"events-{now:%Y-%m-%d}.jsonl"
        try:
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, default=str) + "\n")
        except OSError:
            log.exception("could not write event log")

    def report(self, sink_rows_written: int, sink_rows_pending: int, write_errors: int) -> None:
        now = time.monotonic()
        elapsed = max(now - self._interval_start, 1e-9)
        rates = {}
        parts = []
        for k in sorted(self.expected | set(self._interval_counts)):
            n = self._interval_counts.get(k, 0)
            age = now - self.last_seen[k] if k in self.last_seen else None
            rates[k] = {"msgs": n, "per_s": round(n / elapsed, 2),
                        "last_msg_age_s": None if age is None else round(age, 1)}
            flag = "  <-- SILENT" if n == 0 else ""
            age_txt = "never" if age is None else f"{age:.1f}s ago"
            parts.append(f"  {k:<40} {n / elapsed:8.1f} msg/s   last {age_txt}{flag}")
        free_gb = shutil.disk_usage(self.data_dir if self.data_dir.exists() else ".").free / 1e9
        log.info("stats over last %.0fs:\n%s\n  rows written %d, pending %d, write errors %d, "
                 "parse errors %d, reconnects %d, disk free %.1f GB",
                 elapsed, "\n".join(parts), sink_rows_written, sink_rows_pending, write_errors,
                 self.parse_errors, self.reconnects, free_gb)
        if free_gb < 5:
            log.warning("LOW DISK SPACE: %.1f GB free", free_gb)
        self.event("stats", interval_s=round(elapsed, 1), streams=rates,
                   rows_written=sink_rows_written, rows_pending=sink_rows_pending,
                   write_errors=write_errors, parse_errors=self.parse_errors,
                   reconnects=self.reconnects, disk_free_gb=round(free_gb, 1))
        self._interval_counts.clear()
        self._interval_start = now
