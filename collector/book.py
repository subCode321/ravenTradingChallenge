"""Local order book kept in sync from Binance's diff-depth stream plus a REST snapshot.

Pure logic, no I/O: the caller feeds stream events and snapshots in and reads the book out.

Binance's procedure (docs checked 2 Dec 2026), which differs between markets:

SPOT  (<sym>@depth@100ms, snapshot GET /api/v3/depth)
  1. Buffer events; note U of the first one.
  2. Fetch a snapshot. If its lastUpdateId < that first U, it is too old: fetch again.
  3. Drop buffered events with u <= lastUpdateId.
  4. The first remaining event must satisfy U <= lastUpdateId + 1 <= u.
  5. Afterwards: ignore events with u < local id; if U > local id + 1 an event was missed
     -> the book is wrong, start over. Normally U == previous u + 1.

USD-M FUTURES  (<sym>@depth@100ms on /public, snapshot GET /fapi/v1/depth)
  1. Buffer events, fetch a snapshot.
  2. Drop events with u < lastUpdateId.
  3. The first processed event must satisfy U <= lastUpdateId <= u.
  4. Afterwards every event's pu must equal the previous event's u, else start over.

Both: quantities are absolute; 0 removes the level; removing a level we don't have is normal.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass
from enum import Enum
from typing import Any


class Rule(str, Enum):
    SPOT = "spot"
    FUTURES = "futures"


class Result(str, Enum):
    BUFFERED = "buffered"          # not synced yet; kept for when the snapshot arrives
    IGNORED = "ignored"            # older than the book; nothing to do
    APPLIED = "applied"            # book updated
    GAP = "gap"                    # an event was missed; book discarded, resync needed
    SNAPSHOT_TOO_OLD = "snapshot_too_old"   # spot: fetch another snapshot
    WAITING = "waiting"            # snapshot applied; waiting for the event that bridges it
    SYNCED = "synced"              # snapshot + buffered events applied; book is live


@dataclass(frozen=True)
class DepthEvent:
    first_id: int                  # U
    last_id: int                   # u
    prev_last_id: int | None       # pu (futures only)
    bids: list[list[str]]
    asks: list[list[str]]

    @classmethod
    def from_payload(cls, d: dict[str, Any]) -> DepthEvent:
        return cls(int(d["U"]), int(d["u"]), None if d.get("pu") is None else int(d["pu"]),
                   d.get("b", []), d.get("a", []))


class OrderBook:
    """Price -> quantity maps for each side plus the sync state machine."""

    def __init__(self, rule: Rule) -> None:
        self.rule = Rule(rule)
        self.bids: dict[float, float] = {}
        self.asks: dict[float, float] = {}
        self.update_id: int | None = None     # id of the last change applied
        self.live = False
        self._buffer: list[DepthEvent] = []
        self._snapshot_id: int | None = None  # seeded from a snapshot, not yet bridged

    # ---- state -----------------------------------------------------------------

    def reset(self) -> None:
        self.bids.clear()
        self.asks.clear()
        self.update_id = None
        self.live = False
        self._buffer.clear()
        self._snapshot_id = None

    @property
    def buffered(self) -> int:
        return len(self._buffer)

    @property
    def awaiting_snapshot(self) -> bool:
        return not self.live and self._snapshot_id is None

    # ---- inputs ----------------------------------------------------------------

    def on_event(self, ev: DepthEvent) -> Result:
        if self.live:
            return self._apply_live(ev)
        if self._snapshot_id is not None:
            return self._bridge(ev)
        self._buffer.append(ev)
        return Result.BUFFERED

    def on_snapshot(self, last_update_id: int, bids: list[list[str]], asks: list[list[str]]) -> Result:
        """Seed the book from a REST snapshot and replay the buffered events."""
        if self.rule is Rule.SPOT and self._buffer and last_update_id < self._buffer[0].first_id:
            return Result.SNAPSHOT_TOO_OLD
        self.bids = {float(p): float(q) for p, q in bids if float(q) > 0}
        self.asks = {float(p): float(q) for p, q in asks if float(q) > 0}
        self.update_id = last_update_id
        self._snapshot_id = last_update_id
        pending, self._buffer = self._buffer, []
        for ev in pending:
            r = self.on_event(ev)
            if r is Result.GAP:
                return Result.GAP
        return Result.SYNCED if self.live else Result.WAITING

    # ---- internals -------------------------------------------------------------

    def _bridge(self, ev: DepthEvent) -> Result:
        """First event after the snapshot: drop stale ones, check it covers the snapshot id."""
        sid = self._snapshot_id
        assert sid is not None
        if self.rule is Rule.SPOT:
            if ev.last_id <= sid:
                return Result.IGNORED
            if ev.first_id > sid + 1:
                self.reset()
                return Result.GAP
        else:
            if ev.last_id < sid:
                return Result.IGNORED
            if ev.first_id > sid:
                self.reset()
                return Result.GAP
        self._apply(ev)
        self._snapshot_id = None
        self.live = True
        return Result.APPLIED

    def _apply_live(self, ev: DepthEvent) -> Result:
        assert self.update_id is not None
        if self.rule is Rule.SPOT:
            if ev.last_id < self.update_id:
                return Result.IGNORED
            if ev.first_id > self.update_id + 1:
                self.reset()
                return Result.GAP
        else:
            if ev.last_id <= self.update_id:
                return Result.IGNORED          # duplicate / already applied
            if ev.prev_last_id != self.update_id:
                self.reset()
                return Result.GAP
        self._apply(ev)
        return Result.APPLIED

    def _apply(self, ev: DepthEvent) -> None:
        for side, levels in ((self.bids, ev.bids), (self.asks, ev.asks)):
            for p, q in levels:
                price, qty = float(p), float(q)
                if qty == 0.0:
                    side.pop(price, None)      # may not exist; that's normal
                else:
                    side[price] = qty
        self.update_id = ev.last_id

    # ---- outputs ---------------------------------------------------------------

    def top(self, n: int) -> tuple[list[float], list[float], list[float], list[float]]:
        """Best n levels: (bid_px desc, bid_qty, ask_px asc, ask_qty)."""
        bp = heapq.nlargest(n, self.bids)
        ap = heapq.nsmallest(n, self.asks)
        return bp, [self.bids[p] for p in bp], ap, [self.asks[p] for p in ap]

    def crossed(self) -> bool:
        return bool(self.bids) and bool(self.asks) and max(self.bids) >= min(self.asks)
