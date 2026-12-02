"""Mark price, liquidations and Bybit: parsers, plus end-to-end runs against fake servers."""

import asyncio
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pyarrow.dataset as ds
from websockets.asyncio.server import serve

from collector.app import run
from collector.config import ConnectionConfig, Settings
from collector.parsing import parse_bybit, parse_message

KW = dict(ts_local=1_796_169_600_000_000, conn_id="c", recv_seq=1)


# ----------------------------------------------------------------- parsers (doc payloads)

def test_mark_price():
    data = {"e": "markPriceUpdate", "E": 1562305380000, "s": "BTCUSDT", "p": "11794.15000000",
            "ap": "11794.15", "i": "11784.62659091", "P": "11784.25641265", "r": "0.00038167",
            "T": 1562306400000}
    table, row = parse_message("btcusdt@markPrice@1s", data, venue="binance_um", **KW)
    assert table == "mark"
    assert row["mark_px"] == 11794.15 and row["index_px"] == 11784.62659091
    assert row["funding_rate"] == 0.00038167 and row["next_funding_time"] == 1562306400000_000


def test_liquidation():
    data = {"e": "forceOrder", "E": 1568014460893, "o": {
        "s": "BTCUSDT", "S": "SELL", "o": "LIMIT", "f": "IOC", "q": "0.014", "p": "9910",
        "ap": "9910", "X": "FILLED", "l": "0.014", "z": "0.014", "T": 1568014460893}}
    table, row = parse_message("btcusdt@forceOrder", data, venue="binance_um", **KW)
    assert table == "liquidations"
    assert row["side"] == "SELL" and row["filled_qty"] == 0.014 and row["avg_price"] == 9910.0
    assert row["ts_trade"] == 1568014460893_000


def test_bybit_orderbook_level1():
    msg = {"topic": "orderbook.1.BTCUSDT", "type": "snapshot", "ts": 1672304484978,
           "data": {"s": "BTCUSDT", "b": [["16493.50", "0.006"]], "a": [["16611.00", "0.029"]],
                    "u": 18521288, "seq": 7961638724}, "cts": 1672304484976}
    [(table, row)] = parse_bybit(msg, venue="bybit_linear", **KW)
    assert table == "bbo" and row["update_id"] == 18521288
    assert (row["bid_px"], row["ask_qty"]) == (16493.5, 0.029)
    assert row["ts_exchange"] == 1672304484978_000 and row["ts_txn"] == 1672304484976_000


def test_bybit_trades_many_per_message():
    msg = {"topic": "publicTrade.BTCUSDT", "type": "snapshot", "ts": 1672304486868, "data": [
        {"T": 1672304486865, "s": "BTCUSDT", "S": "Buy", "v": "0.001", "p": "16578.50", "L": "PlusTick",
         "i": "20f43950-d8dd-5b31-9112-a178eb6023af", "BT": False, "seq": 1783284617},
        {"T": 1672304486866, "s": "BTCUSDT", "S": "Sell", "v": "0.002", "p": "16578.00",
         "i": "2290000000067", "BT": False, "seq": 1783284618}]}
    rows = parse_bybit(msg, venue="bybit_linear", **KW)
    assert [t for t, _ in rows] == ["trades_bybit", "trades_bybit"]
    assert rows[0][1]["is_buyer_maker"] is False      # taker bought
    assert rows[1][1]["is_buyer_maker"] is True       # taker sold
    assert rows[1][1]["trade_id"] == "2290000000067"


# ----------------------------------------------------------------- end to end

def settings(tmp_path: Path, conn: ConnectionConfig, **kw) -> Settings:
    base = dict(flush_interval_s=0.3, stats_interval_s=0.5, silence_timeout_s=60,
                max_connection_age_s=3600, keep_awake=False)
    base.update(kw)
    return Settings(data_dir=tmp_path / "data", log_dir=tmp_path / "logs", connections=(conn,), **base)


async def run_against(handler, tmp_path, make_conn, seconds, **kw):
    async with serve(handler, "127.0.0.1", 0) as srv:
        port = srv.sockets[0].getsockname()[1]
        stop = asyncio.Event()
        task = asyncio.create_task(run(settings(tmp_path, make_conn(port), **kw), stop))
        await asyncio.sleep(seconds)
        stop.set()
        await asyncio.wait_for(task, 15)


def events(tmp_path):
    return [json.loads(l) for f in sorted((tmp_path / "logs").glob("events-*.jsonl"))
            for l in f.read_text().splitlines()]


def test_sparse_liquidation_stream_does_not_trigger_reconnects(tmp_path):
    connections = 0

    async def handler(ws):
        nonlocal connections
        connections += 1
        streams = parse_qs(urlparse(ws.request.path).query)["streams"][0].split("/")
        assert "btcusdt@forceOrder" in streams
        while True:   # mark price only; no liquidation ever happens
            await ws.send(json.dumps({"stream": "btcusdt@markPrice@1s", "data": {
                "e": "markPriceUpdate", "E": 1, "s": "BTCUSDT", "p": "100", "i": "100",
                "P": "100", "r": "0.0001", "T": 2}}))
            await asyncio.sleep(0.02)

    def conn(port):
        return ConnectionConfig("m", "binance_um", f"ws://127.0.0.1:{port}/stream",
                                ("btcusdt@markPrice@1s", "btcusdt@forceOrder"),
                                sparse_streams=("btcusdt@forceOrder",))

    asyncio.run(run_against(handler, tmp_path, conn, 2.5, silence_timeout_s=1.0))
    assert connections == 1
    assert not [e for e in events(tmp_path) if e["event"] == "disconnected"]
    assert ds.dataset(tmp_path / "data" / "mark", format="parquet").count_rows() > 20


class FakeBybit:
    def __init__(self, reject=False):
        self.subscribed: list[str] = []
        self.pings = 0
        self.reject = reject

    async def handler(self, ws):
        sub = json.loads(await ws.recv())
        assert sub["op"] == "subscribe"
        self.subscribed = sub["args"]
        await ws.send(json.dumps({"success": not self.reject, "ret_msg": "" if not self.reject else "bad topic",
                                  "op": "subscribe", "conn_id": "x"}))
        if self.reject:
            await asyncio.sleep(5)
            return

        async def reader():
            async for raw in ws:
                if json.loads(raw).get("op") == "ping":
                    self.pings += 1
                    await ws.send(json.dumps({"success": True, "ret_msg": "pong", "op": "ping"}))

        r = asyncio.create_task(reader())
        u = 0
        try:
            while True:
                u += 1
                await ws.send(json.dumps({"topic": "orderbook.1.BTCUSDT", "type": "snapshot", "ts": 1,
                                          "cts": 1, "data": {"s": "BTCUSDT", "b": [["100.0", "1"]],
                                                             "a": [["100.1", "2"]], "u": u, "seq": u}}))
                await ws.send(json.dumps({"topic": "publicTrade.BTCUSDT", "type": "snapshot", "ts": 1,
                                          "data": [{"T": 1, "s": "BTCUSDT", "S": "Buy", "v": "0.1",
                                                    "p": "100.1", "i": f"t{u}", "BT": False, "seq": u}]}))
                await asyncio.sleep(0.01)
        finally:
            r.cancel()


def bybit_conn(port):
    return ConnectionConfig("by", "bybit_linear", f"ws://127.0.0.1:{port}/v5/public/linear",
                            ("orderbook.1.BTCUSDT", "publicTrade.BTCUSDT"), protocol="bybit")


def test_bybit_subscribes_and_writes(tmp_path):
    fake = FakeBybit()
    asyncio.run(run_against(fake.handler, tmp_path, bybit_conn, 1.5))
    assert fake.subscribed == ["orderbook.1.BTCUSDT", "publicTrade.BTCUSDT"]
    bbo = ds.dataset(tmp_path / "data" / "bbo", format="parquet").to_table()
    trades = ds.dataset(tmp_path / "data" / "trades_bybit", format="parquet").to_table()
    assert bbo.num_rows > 20 and trades.num_rows > 20
    assert set(bbo.column("venue").to_pylist()) == {"bybit_linear"}
    assert any(e["event"] == "healthy" for e in events(tmp_path))


def test_bybit_rejected_subscription_is_reported(tmp_path):
    fake = FakeBybit(reject=True)
    asyncio.run(run_against(fake.handler, tmp_path, bybit_conn, 1.0))
    assert any(e["event"] == "subscribe_failed" for e in events(tmp_path))
