"""End-to-end tests against a local fake Binance combined-stream server."""

import asyncio
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pyarrow.dataset as ds
from websockets.asyncio.server import serve

from collector.app import run
from collector.config import ConnectionConfig, Settings


def payload(stream: str, i: int) -> dict:
    if stream.endswith("@bookTicker"):
        return {"u": i, "s": "BTCUSDT", "b": "100.0", "B": "1", "a": "100.1", "A": "1"}
    if stream.endswith("@aggTrade"):
        return {"e": "aggTrade", "E": 1, "s": "BTCUSDT", "a": i, "p": "100.0", "q": "0.1",
                "f": i, "l": i, "T": 1, "m": False}
    return {"lastUpdateId": i, "bids": [["100.0", "1"]], "asks": [["100.1", "1"]]}


class FakeBinance:
    """Serves ?streams=a/b/c, one message per stream every 10 ms.

    mute:          streams the server accepts but never sends (wrong-route simulation)
    drop_after:    close each connection after this many messages (connection drop)
    """

    def __init__(self, mute=(), drop_after=None):
        self.mute = set(mute)
        self.drop_after = drop_after
        self.connections = 0
        self.counter = 0

    async def handler(self, ws):
        self.connections += 1
        streams = parse_qs(urlparse(ws.request.path).query)["streams"][0].split("/")
        sent = 0
        while True:
            for s in streams:
                if s in self.mute:
                    continue
                self.counter += 1
                await ws.send(json.dumps({"stream": s, "data": payload(s, self.counter)}))
                sent += 1
                if self.drop_after and sent >= self.drop_after:
                    await ws.close()
                    return
            await asyncio.sleep(0.01)


def settings_for(tmp_path: Path, port: int, streams, **kw) -> Settings:
    conn = ConnectionConfig("fake", "binance_spot", f"ws://127.0.0.1:{port}/stream", tuple(streams))
    base = dict(flush_interval_s=0.3, stats_interval_s=0.5, silence_timeout_s=60,
                max_connection_age_s=3600, healthy_timeout_s=2, keep_awake=False)
    base.update(kw)
    return Settings(data_dir=tmp_path / "data", log_dir=tmp_path / "logs", connections=(conn,), **base)


async def run_for(server: FakeBinance, tmp_path: Path, streams, seconds: float, **kw):
    async with serve(server.handler, "127.0.0.1", 0) as srv:
        port = srv.sockets[0].getsockname()[1]
        stop = asyncio.Event()
        task = asyncio.create_task(run(settings_for(tmp_path, port, streams, **kw), stop))
        await asyncio.sleep(seconds)
        stop.set()
        await asyncio.wait_for(task, 15)


def events(tmp_path: Path) -> list[dict]:
    out = []
    for f in sorted((tmp_path / "logs").glob("events-*.jsonl")):
        out += [json.loads(line) for line in f.read_text().splitlines()]
    return out


def read(tmp_path: Path, table: str):
    return ds.dataset(tmp_path / "data" / table, format="parquet").to_table()


STREAMS = ["btcusdt@bookTicker", "btcusdt@aggTrade", "btcusdt@depth10@100ms"]


def test_happy_path_writes_all_three_tables(tmp_path):
    asyncio.run(run_for(FakeBinance(), tmp_path, STREAMS, 1.5))
    for table in ("bbo", "trades", "depth"):
        t = read(tmp_path, table)
        assert t.num_rows > 20, table
        assert t.column("ts_local").null_count == 0
    kinds = [e["event"] for e in events(tmp_path)]
    assert kinds[0] == "started" and "connected" in kinds and "healthy" in kinds
    assert kinds[-1] == "stopped"


def test_silent_stream_triggers_reconnect(tmp_path):
    server = FakeBinance(mute={"btcusdt@aggTrade"})
    asyncio.run(run_for(server, tmp_path, STREAMS, 3.5, silence_timeout_s=1.0))
    assert server.connections >= 2
    reasons = [e["reason"] for e in events(tmp_path) if e["event"] == "disconnected"]
    assert any("btcusdt@aggTrade delivered nothing" in r for r in reasons), reasons


def test_dropped_connection_reconnects_and_keeps_writing(tmp_path):
    server = FakeBinance(drop_after=30)
    asyncio.run(run_for(server, tmp_path, STREAMS, 2.5))
    assert server.connections >= 2
    t = read(tmp_path, "bbo")
    assert len(set(t.column("conn_id").to_pylist())) >= 2


def test_planned_rotation_overlaps_with_no_gap(tmp_path):
    server = FakeBinance()
    asyncio.run(run_for(server, tmp_path, ["btcusdt@bookTicker"], 3.0, max_connection_age_s=1.0))
    assert any(e["event"] == "rotated" for e in events(tmp_path))
    assert not any(e["event"] == "disconnected" for e in events(tmp_path))
    ts = sorted(read(tmp_path, "bbo").column("ts_local").to_pylist())
    max_gap_ms = max(b - a for a, b in zip(ts, ts[1:])) / 1000
    assert max_gap_ms < 200, f"gap of {max_gap_ms:.0f} ms at a rotation seam"
