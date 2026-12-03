"""One WebSocket connection (Session) and the loop that keeps it alive (supervise).

Failure modes handled here (brief §2.5):

* Drops and Binance's scheduled 24 h disconnect -> reconnect with backoff; planned
  rotations overlap the new connection with the old one, so no gap at the seam.
* Keepalive -> the websockets library answers Binance's pings automatically, and sends
  its own pings so a dead TCP connection is noticed within ping_interval + ping_timeout.
* A subscription that silently delivers nothing (e.g. a stream on the wrong futures
  route) -> per-stream silence watchdog closes the connection and logs which stream.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from datetime import datetime, timezone

from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

from .booktracker import BookTracker
from .clock import now_us
from .config import ConnectionConfig, Settings
from .parsing import UnknownStream, parse_bybit, parse_message, stream_kind
from .stats import Stats
from .writer import ParquetSink

log = logging.getLogger(__name__)


class Session:
    """A single WebSocket connection to one Binance route."""

    def __init__(self, cfg: ConnectionConfig, settings: Settings, sink: ParquetSink,
                 stats: Stats, generation: int) -> None:
        self.cfg = cfg
        self.settings = settings
        self.sink = sink
        self.stats = stats
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self.conn_id = f"{cfg.name}-{stamp}-{generation}"
        self.last_msg: dict[str, float | None] = {s: None for s in cfg.watched_streams}
        self.healthy = asyncio.Event()        # set once every watched stream has delivered
        # Diff-depth streams feed a local order book instead of being written raw.
        # A new connection always starts a fresh book: after a reconnect it must resync.
        self.trackers: dict[str, BookTracker] = {}
        for s in (cfg.streams if cfg.protocol == "binance" else ()):
            symbol, kind = stream_kind(s)
            if kind == "book":
                if cfg.book is None:
                    raise ValueError(f"{cfg.name}: {s} is a diff-depth stream but [connections.book] is missing")
                self.trackers[s] = BookTracker(stream=s, venue=cfg.venue, symbol=symbol, cfg=cfg.book,
                                               sink=sink, stats=stats, conn_id=self.conn_id)
        self.messages = 0
        self.close_reason: str | None = None
        self._ws = None
        self._opened_at: float | None = None

    async def close(self, reason: str) -> None:
        if self.close_reason is None:
            self.close_reason = reason
        if self._ws is not None:
            await self._ws.close()

    async def run(self) -> str:
        """Connect and pump messages until the connection ends. Returns why it ended."""
        url = self.cfg.full_url()
        async with connect(url, open_timeout=15, ping_interval=20, ping_timeout=60,
                           close_timeout=5, max_size=2**22) as ws:
            self._ws = ws
            self._opened_at = time.monotonic()
            log.info("[%s] connected (%s)", self.conn_id, url)
            self.stats.event("connected", conn_id=self.conn_id, connection=self.cfg.name, url=url)
            helpers = [asyncio.create_task(self._watchdog())]
            if self.cfg.protocol == "bybit":
                # Bybit: subscribe by message, and keep the connection alive with an
                # application-level {"op": "ping"} every 20 s (Bybit's recommendation).
                await ws.send(json.dumps({"op": "subscribe", "args": list(self.cfg.streams)}))
                helpers.append(asyncio.create_task(self._bybit_ping(ws)))
            try:
                async for raw in ws:
                    # Stamp receive time first, before any parsing (brief Appendix B).
                    ts_local = now_us()
                    self.messages += 1
                    self._handle(raw, ts_local)
            except asyncio.CancelledError:
                # Ctrl+C / process stop: say so, rather than blaming the server.
                self.close_reason = self.close_reason or "process shutdown"
                raise
            finally:
                for h in helpers:
                    h.cancel()
                for h in helpers:
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await h
                # On a planned rotation the new connection's book is already valid and
                # takes over, so the old one stops quietly instead of flagging invalid.
                planned = self.close_reason == "planned rotation"
                for t in self.trackers.values():
                    t.close(f"connection closed: {self.close_reason or 'closed by server'}",
                            mark_invalid=not planned)
        return self.close_reason or "closed by server"

    async def _bybit_ping(self, ws) -> None:
        while True:
            await asyncio.sleep(20)
            await ws.send(json.dumps({"op": "ping"}))

    def _handle_bybit(self, raw: str | bytes, ts_local: int) -> None:
        try:
            msg = json.loads(raw)
        except ValueError:
            self.stats.parse_errors += 1
            log.warning("[%s] unexpected message: %.200r", self.conn_id, raw)
            return
        if "topic" not in msg:
            # Control message: subscribe ack or pong.
            if msg.get("op") == "subscribe" and not msg.get("success", False):
                reason = f"Bybit rejected the subscription: {msg.get('ret_msg')!r}"
                log.error("[%s] %s", self.conn_id, reason)
                self.stats.event("subscribe_failed", conn_id=self.conn_id, message=msg)
                asyncio.get_running_loop().create_task(self.close(reason))
            return
        try:
            rows = parse_bybit(msg, venue=self.cfg.venue, ts_local=ts_local,
                               conn_id=self.conn_id, recv_seq=self.messages)
        except (UnknownStream, KeyError, ValueError, TypeError, IndexError) as e:
            self.stats.parse_errors += 1
            log.warning("[%s] could not parse Bybit message (%r): %.200r", self.conn_id, e, msg)
            return
        for table, row in rows:
            self.sink.add(table, row)
        self._seen(msg["topic"])

    def _handle(self, raw: str | bytes, ts_local: int) -> None:
        if self.cfg.protocol == "bybit":
            self._handle_bybit(raw, ts_local)
            return
        try:
            msg = json.loads(raw)
            stream, data = msg["stream"], msg["data"]
        except (ValueError, KeyError, TypeError):
            self.stats.parse_errors += 1
            log.warning("[%s] unexpected message: %.200r", self.conn_id, raw)
            return
        tracker = self.trackers.get(stream)
        if tracker is not None:
            try:
                tracker.on_message(data, ts_local, self.messages)
            except (KeyError, ValueError, TypeError) as e:
                self.stats.parse_errors += 1
                log.warning("[%s] bad depth event on %s (%r): %.200r", self.conn_id, stream, e, data)
                return
            self._seen(stream)
            return
        try:
            table, row = parse_message(stream, data, venue=self.cfg.venue, ts_local=ts_local,
                                       conn_id=self.conn_id, recv_seq=self.messages)
        except (UnknownStream, KeyError, ValueError, TypeError) as e:
            self.stats.parse_errors += 1
            log.warning("[%s] could not parse %s message (%r): %.200r", self.conn_id, stream, e, data)
            return
        self.sink.add(table, row)
        self._seen(stream)

    def _seen(self, stream: str) -> None:
        self.stats.on_message(self.cfg.venue, stream)
        if stream in self.last_msg:
            self.last_msg[stream] = time.monotonic()
            # Healthy = every stream delivering and every local book synced, so a planned
            # rotation only hands over to a connection whose books are already valid.
            if (not self.healthy.is_set() and all(v is not None for v in self.last_msg.values())
                    and all(t.valid for t in self.trackers.values())):
                self.healthy.set()
                self.stats.event("healthy", conn_id=self.conn_id)

    async def _watchdog(self) -> None:
        timeout = self.settings.silence_timeout_s
        while True:
            await asyncio.sleep(min(5.0, timeout / 4))
            now = time.monotonic()
            for stream, seen in self.last_msg.items():
                ref = seen if seen is not None else self._opened_at
                if now - ref > timeout:
                    what = "delivered nothing since connecting" if seen is None else "went silent"
                    reason = f"stream {stream} {what} for {now - ref:.0f}s"
                    log.error("[%s] %s -- reconnecting", self.conn_id, reason)
                    await self.close(reason)
                    return


async def supervise(cfg: ConnectionConfig, settings: Settings, sink: ParquetSink,
                    stats: Stats, stop: asyncio.Event) -> None:
    """Keep one connection alive until `stop` is set."""
    for s in cfg.watched_streams:   # sparse streams appear in stats once they deliver
        stats.expect(cfg.venue, s)

    generation = 0
    backoff = 1.0
    current: tuple[Session, asyncio.Task] | None = None
    rotate_after = settings.max_connection_age_s

    while not stop.is_set():
        generation += 1
        session = Session(cfg, settings, sink, stats, generation)
        task = asyncio.create_task(session.run())

        if current is not None:
            # Planned rotation: keep the old connection until the new one is delivering.
            old_session, old_task = current
            try:
                await asyncio.wait_for(session.healthy.wait(), settings.healthy_timeout_s)
            except TimeoutError:
                log.warning("[%s] new connection not healthy after %.0fs; keeping the old one",
                            session.conn_id, settings.healthy_timeout_s)
                await session.close("rotation attempt failed")
                await _finish(task)
                session, task = old_session, old_task
                rotate_after = 60.0   # try again soon, well before Binance's 24 h cut
            else:
                await old_session.close("planned rotation")
                await _finish(old_task)
                stats.event("rotated", old=old_session.conn_id, new=session.conn_id)
                rotate_after = settings.max_connection_age_s
        current = (session, task)

        age_limit = asyncio.create_task(asyncio.sleep(rotate_after))
        stopped = asyncio.create_task(stop.wait())
        done, _ = await asyncio.wait({task, age_limit, stopped}, return_when=asyncio.FIRST_COMPLETED)
        age_limit.cancel()
        stopped.cancel()

        if stopped in done:
            await session.close("shutdown")
            await _finish(task)
            return

        if task not in done:
            log.info("[%s] reached max age; rotating with overlap", session.conn_id)
            continue   # loop opens the next connection while this one keeps running

        # The connection ended on its own.
        current = None
        rotate_after = settings.max_connection_age_s
        reason = _describe_end(task)
        stats.reconnects += 1
        stats.event("disconnected", conn_id=session.conn_id, connection=cfg.name,
                    reason=reason, messages=session.messages)
        backoff = 1.0 if session.messages > 0 else min(backoff * 2, 60.0)
        log.warning("[%s] connection ended: %s. Reconnecting in %.0fs", session.conn_id, reason, backoff)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), backoff)


async def _finish(task: asyncio.Task) -> None:
    with contextlib.suppress(Exception, asyncio.CancelledError):
        await asyncio.wait_for(task, 10)


def _describe_end(task: asyncio.Task) -> str:
    if task.cancelled():
        return "cancelled"
    exc = task.exception()
    if exc is None:
        return task.result()
    if isinstance(exc, InvalidStatus):
        code = exc.response.status_code
        hint = " (451 = Binance blocks this location)" if code == 451 else ""
        return f"server refused the connection: HTTP {code}{hint}"
    return f"{type(exc).__name__}: {exc}"
