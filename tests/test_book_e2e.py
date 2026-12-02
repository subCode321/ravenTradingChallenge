"""End-to-end: a fake exchange keeps a true order book, streams diffs over WebSocket and
serves REST snapshots over HTTP. Every valid row the collector writes must equal the true
book at that row's update id."""

import asyncio
import json
import random
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pyarrow.dataset as ds
import pytest
from websockets.asyncio.server import serve

from collector.app import run
from collector.config import BookConfig, ConnectionConfig, Settings

LEVELS = 5


class FakeExchange:
    def __init__(self, rule: str, drop_event_numbers=(), seed=1):
        self.rule = rule
        self.rng = random.Random(seed)
        self.lock = threading.Lock()
        # Fixed price grid that can never cross: bids <= 100.0 < 100.1 <= asks.
        self.bids = {round(100.0 - 0.1 * k, 1): 1.0 for k in range(40)}
        self.asks = {round(100.1 + 0.1 * k, 1): 1.0 for k in range(40)}
        self.uid = 1000
        self.truth: dict[int, tuple] = {}
        self.events = 0
        self.drop = set(drop_event_numbers)
        self.snapshots_served = 0

    def _top(self):
        bp = sorted((p for p, q in self.bids.items()), reverse=True)[:LEVELS]
        ap = sorted(p for p in self.asks)[:LEVELS]
        return bp, [self.bids[p] for p in bp], ap, [self.asks[p] for p in ap]

    def step(self) -> dict:
        with self.lock:
            prev_u = self.uid
            first = self.uid + 1
            self.uid += self.rng.randint(1, 3)
            b, a = [], []
            for _ in range(self.rng.randint(1, 4)):
                side, out = (self.bids, b) if self.rng.random() < 0.5 else (self.asks, a)
                k = self.rng.randint(0, 7)
                price = round(100.0 - 0.1 * k, 1) if side is self.bids else round(100.1 + 0.1 * k, 1)
                qty = self.rng.choice([0.0, 0.5, 1.0, 2.0, 3.5])
                if qty == 0:
                    side.pop(price, None)
                else:
                    side[price] = qty
                out.append([f"{price:.8f}", f"{qty:.8f}"])
            self.truth[self.uid] = self._top()
            self.events += 1
            ev = {"e": "depthUpdate", "E": 1_764_700_000_000 + self.events, "s": "BTCUSDT",
                  "U": first, "u": self.uid, "b": b, "a": a}
            if self.rule == "futures":
                ev["pu"] = prev_u
                ev["T"] = ev["E"] - 1
            return ev

    def snapshot(self) -> dict:
        with self.lock:
            self.snapshots_served += 1
            return {"lastUpdateId": self.uid,
                    "bids": [[f"{p:.8f}", f"{q:.8f}"] for p, q in sorted(self.bids.items(), reverse=True)],
                    "asks": [[f"{p:.8f}", f"{q:.8f}"] for p, q in sorted(self.asks.items())]}

    async def ws_handler(self, ws):
        stream = parse_qs(urlparse(ws.request.path).query)["streams"][0]
        while True:
            ev = self.step()
            if self.events not in self.drop:
                await ws.send(json.dumps({"stream": stream, "data": ev}))
            await asyncio.sleep(0.01)


def http_server(exchange: FakeExchange) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps(exchange.snapshot()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


async def run_book(tmp_path: Path, exchange: FakeExchange, seconds: float, **book_kw):
    httpd = http_server(exchange)
    try:
        async with serve(exchange.ws_handler, "127.0.0.1", 0) as srv:
            port = srv.sockets[0].getsockname()[1]
            book = BookConfig(rule=exchange.rule,
                              snapshot_url=f"http://127.0.0.1:{httpd.server_port}/depth?symbol={{symbol}}",
                              levels=LEVELS, min_fetch_interval_s=0.2, **book_kw)
            conn = ConnectionConfig("book", "binance_um", f"ws://127.0.0.1:{port}/stream",
                                    ("btcusdt@depth@100ms",), book)
            settings = Settings(data_dir=tmp_path / "data", log_dir=tmp_path / "logs", connections=(conn,),
                                flush_interval_s=0.3, stats_interval_s=0.5, silence_timeout_s=60,
                                max_connection_age_s=3600, keep_awake=False)
            stop = asyncio.Event()
            task = asyncio.create_task(run(settings, stop))
            await asyncio.sleep(seconds)
            stop.set()
            await asyncio.wait_for(task, 15)
    finally:
        httpd.shutdown()
    return ds.dataset(tmp_path / "data" / "book", format="parquet").to_table().to_pylist()


def events(tmp_path: Path) -> list[dict]:
    return [json.loads(line) for f in sorted((tmp_path / "logs").glob("events-*.jsonl"))
            for line in f.read_text().splitlines()]


def assert_rows_match_truth(rows, exchange):
    valid = [r for r in rows if r["book_valid"]]
    assert len(valid) > 50
    for r in valid:
        got = (r["bid_px"], r["bid_qty"], r["ask_px"], r["ask_qty"])
        assert got == exchange.truth[r["update_id"]], f"book wrong at update id {r['update_id']}"
    return valid


@pytest.mark.parametrize("rule", ["spot", "futures"])
def test_local_book_matches_true_book(tmp_path, rule):
    ex = FakeExchange(rule)
    rows = asyncio.run(run_book(tmp_path, ex, 2.0))
    assert_rows_match_truth(rows, ex)
    last = max(rows, key=lambda r: r["ts_local"])
    assert last["book_valid"] is False       # shutdown marks the book invalid


@pytest.mark.parametrize("rule", ["spot", "futures"])
def test_missed_event_invalidates_then_resyncs(tmp_path, rule):
    ex = FakeExchange(rule, drop_event_numbers={80})
    rows = asyncio.run(run_book(tmp_path, ex, 2.5))
    assert_rows_match_truth(rows, ex)
    flags = [r["book_valid"] for r in sorted(rows, key=lambda r: r["ts_local"])]
    first_invalid = flags.index(False)
    assert any(flags[first_invalid + 1:]), "book never became valid again after the gap"
    reasons = [e["reason"] for e in events(tmp_path) if e["event"] == "book_invalid"]
    assert any("missed event" in r for r in reasons), reasons
    assert ex.snapshots_served >= 2


@pytest.mark.parametrize("rule", ["spot", "futures"])
def test_periodic_refresh_self_check_and_no_gap(tmp_path, rule):
    ex = FakeExchange(rule)
    rows = asyncio.run(run_book(tmp_path, ex, 2.5, refresh_s=0.5))
    assert_rows_match_truth(rows, ex)
    checks = [e for e in events(tmp_path) if e["event"] == "book_refresh_check"]
    assert checks and all(c["top_levels_match"] for c in checks)
    flags = [r["book_valid"] for r in sorted(rows, key=lambda r: r["ts_local"])]
    assert flags.count(False) == 1   # only the shutdown row: refreshes never invalidate
