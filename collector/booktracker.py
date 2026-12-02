"""Drive an OrderBook from one diff-depth stream: fetch snapshots, emit rows, self-check.

* Snapshots come from Binance's REST depth endpoint, fetched in a worker thread so the
  WebSocket loop never blocks. Fetches are spaced at least `min_fetch_interval_s` apart.
* Rows: one per applied event while the book is valid; a single book_valid=False row when
  it stops being valid (missed event, crossed book, disconnect).
* Information boundary: when a snapshot brings the book live, the buffered events are
  replayed, but we only emit the resulting book at the moment the snapshot arrived
  (ts_local = now), never back-dated to the buffered events' receive times. In real time
  that state was not available any earlier.
* Periodic refresh: every `refresh_s` a second book is synced from a fresh snapshot in the
  background while the first keeps serving. When both have applied the same update id
  their top levels are compared (a self-check that the running book had not drifted) and
  the fresh one takes over. No gap.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import urllib.request
from typing import Any, Callable

from .book import DepthEvent, OrderBook, Result, Rule
from .clock import now_us
from .config import BookConfig
from .stats import Stats
from .writer import ParquetSink

log = logging.getLogger(__name__)


def fetch_snapshot(url: str) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "raven-btc-collector"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


class BookTracker:
    def __init__(self, *, stream: str, venue: str, symbol: str, cfg: BookConfig,
                 sink: ParquetSink, stats: Stats, conn_id: str,
                 fetch: Callable[[str], dict[str, Any]] | None = None) -> None:
        self.stream, self.venue, self.symbol = stream, venue, symbol
        self.cfg = cfg
        self.rule = Rule(cfg.rule)
        self.url = cfg.snapshot_url.format(symbol=symbol)
        self.sink, self.stats, self.conn_id = sink, stats, conn_id
        self.fetch = fetch or fetch_snapshot
        self.book = OrderBook(self.rule)
        self.shadow: OrderBook | None = None          # fresh book during a refresh
        self.valid = False                            # what the last emitted row said
        self._fetch_task: asyncio.Task | None = None
        self._last_fetch = float("-inf")
        self._last_seed = time.monotonic()
        self._last_seq = 0
        self.counts = {"gaps": 0, "crossed": 0, "snapshots": 0, "refreshes": 0, "refresh_mismatches": 0}

    # ---- stream input -------------------------------------------------------

    def on_message(self, data: dict[str, Any], ts_local: int, recv_seq: int) -> None:
        self._last_seq = recv_seq
        ev = DepthEvent.from_payload(data)

        if self.shadow is not None and self.shadow.on_event(ev) is Result.GAP:
            self.shadow = None

        r = self.book.on_event(ev)
        if r is Result.APPLIED:
            if not self._emit(ts_local, data, recv_seq):
                return
            self._maybe_swap_shadow()
            if self.shadow is None and time.monotonic() - self._last_seed > self.cfg.refresh_s:
                self.shadow = OrderBook(self.rule)
                self.shadow.on_event(ev)
        elif r is Result.GAP:
            self.counts["gaps"] += 1
            self._invalidate(ts_local, data, recv_seq, f"missed event before U={ev.first_id}")

        if self.book.awaiting_snapshot or (self.shadow is not None and self.shadow.awaiting_snapshot):
            self._ensure_fetch()

    def close(self, reason: str, mark_invalid: bool = True) -> None:
        if self._fetch_task is not None:
            self._fetch_task.cancel()
        if mark_invalid:
            self._invalidate(now_us(), None, self._last_seq, reason)
        else:
            self.book.reset()
            self.valid = False

    # ---- rows ---------------------------------------------------------------

    def _row(self, ts_local: int, data: dict | None, recv_seq: int, valid: bool) -> dict[str, Any]:
        if valid:
            bp, bq, ap, aq = self.book.top(self.cfg.levels)
        else:
            bp = bq = ap = aq = []
        data = data or {}
        return {
            "ts_local": ts_local,
            "ts_exchange": None if data.get("E") is None else int(data["E"]) * 1000,
            "ts_txn": None if data.get("T") is None else int(data["T"]) * 1000,
            "venue": self.venue, "symbol": self.symbol,
            "update_id": self.book.update_id if valid else data.get("u"),
            "first_update_id": data.get("U"), "prev_update_id": data.get("pu"),
            "book_valid": valid,
            "bid_px": bp, "bid_qty": bq, "ask_px": ap, "ask_qty": aq,
            "conn_id": self.conn_id, "recv_seq": recv_seq,
        }

    def _emit(self, ts_local: int, data: dict | None, recv_seq: int) -> bool:
        row = self._row(ts_local, data, recv_seq, valid=True)
        if row["bid_px"] and row["ask_px"] and row["bid_px"][0] >= row["ask_px"][0]:
            self.counts["crossed"] += 1
            self._invalidate(ts_local, data, recv_seq,
                             f"crossed book: bid {row['bid_px'][0]} >= ask {row['ask_px'][0]}")
            return False
        self.sink.add("book", row)
        if not self.valid:
            self.valid = True
            self.stats.event("book_valid", conn_id=self.conn_id, stream=self.stream,
                             update_id=self.book.update_id)
            log.info("[%s] %s book is live (update id %s)", self.conn_id, self.stream, self.book.update_id)
        return True

    def _invalidate(self, ts_local: int, data: dict | None, recv_seq: int, reason: str) -> None:
        self.book.reset()
        self.shadow = None
        if self.valid:
            self.sink.add("book", self._row(ts_local, data, recv_seq, valid=False))
            self.valid = False
        self.stats.event("book_invalid", conn_id=self.conn_id, stream=self.stream, reason=reason)
        log.warning("[%s] %s book invalid: %s", self.conn_id, self.stream, reason)

    # ---- snapshots ----------------------------------------------------------

    def _ensure_fetch(self) -> None:
        if self._fetch_task is None or self._fetch_task.done():
            self._fetch_task = asyncio.get_running_loop().create_task(self._fetch_and_apply())

    async def _fetch_and_apply(self) -> None:
        wait = self.cfg.min_fetch_interval_s - (time.monotonic() - self._last_fetch)
        if wait > 0:
            await asyncio.sleep(wait)
        target = self.book if self.book.awaiting_snapshot else self.shadow
        if target is None or not target.awaiting_snapshot:
            return
        self._last_fetch = time.monotonic()
        try:
            snap = await asyncio.to_thread(self.fetch, self.url)
        except Exception as e:
            self.stats.event("book_snapshot_failed", conn_id=self.conn_id, stream=self.stream, error=repr(e))
            log.warning("[%s] snapshot fetch failed (%r); will retry", self.conn_id, e)
            return
        if target is not self.book and target is not self.shadow:
            return   # the book was reset while we were fetching; the next event retries
        self.counts["snapshots"] += 1
        r = target.on_snapshot(int(snap["lastUpdateId"]), snap["bids"], snap["asks"])
        self.stats.event("book_snapshot", conn_id=self.conn_id, stream=self.stream,
                         last_update_id=snap["lastUpdateId"], result=r.value,
                         for_refresh=target is self.shadow)
        if target is self.book:
            self._last_seed = time.monotonic()
            if r is Result.SYNCED:
                # Emit the replayed book at the time it actually became available.
                self._emit(now_us(), None, self._last_seq)
            elif r is Result.GAP:
                self.counts["gaps"] += 1
                self.stats.event("book_invalid", conn_id=self.conn_id, stream=self.stream,
                                 reason="snapshot did not bridge the buffered events")
        elif r is Result.GAP:
            self.shadow = None

    def _maybe_swap_shadow(self) -> None:
        s = self.shadow
        if s is None or not s.live or s.update_id != self.book.update_id:
            return
        n = self.cfg.levels
        old, new = self.book.top(n), s.top(n)
        match = old == new
        self.counts["refreshes"] += 1
        if not match:
            self.counts["refresh_mismatches"] += 1
        self.stats.event("book_refresh_check", conn_id=self.conn_id, stream=self.stream,
                         update_id=s.update_id, top_levels_match=match,
                         old_best=(old[0][:1], old[2][:1]), new_best=(new[0][:1], new[2][:1]))
        if not match:
            log.warning("[%s] %s refresh: running book differed from a fresh snapshot "
                        "at update id %s; switching to the fresh one", self.conn_id, self.stream, s.update_id)
        self.book, self.shadow = s, None
        self._last_seed = time.monotonic()
