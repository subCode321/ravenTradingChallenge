import asyncio

import pyarrow.dataset as ds

from collector.writer import ParquetSink

HOUR_US = 3_600_000_000
T0 = 1_764_700_000_000_000 // HOUR_US * HOUR_US  # start of an hour


def bbo_row(ts, uid):
    return {"ts_local": ts, "ts_exchange": None, "ts_txn": None, "venue": "binance_spot",
            "symbol": "BTCUSDT", "update_id": uid, "bid_px": 1.0, "bid_qty": 1.0,
            "ask_px": 2.0, "ask_qty": 1.0, "conn_id": "c", "recv_seq": uid}


def test_rows_split_by_hour_and_round_trip(tmp_path):
    sink = ParquetSink(tmp_path)
    sink.add("bbo", bbo_row(T0 + HOUR_US - 1, 1))   # last microsecond of hour 0
    sink.add("bbo", bbo_row(T0 + HOUR_US, 2))       # first microsecond of hour 1
    n = asyncio.run(sink.flush())
    assert n == 2 and sink.rows_pending == 0

    files = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*.parquet"))
    assert len(files) == 2
    assert files[0].startswith("bbo/binance_spot/BTCUSDT/")
    assert files[0].split("/")[4] != files[1].split("/")[4]   # different hour directories
    assert not list(tmp_path.rglob("*.tmp"))

    table = ds.dataset(tmp_path / "bbo", format="parquet").to_table()
    assert sorted(table.column("update_id").to_pylist()) == [1, 2]
    assert table.column("ts_exchange").null_count == 2


def test_failed_write_keeps_rows_for_retry(tmp_path, monkeypatch):
    sink = ParquetSink(tmp_path)
    sink.add("bbo", bbo_row(T0, 1))

    def boom(_):
        raise OSError("disk full")

    monkeypatch.setattr(sink, "write_batches", boom)
    assert asyncio.run(sink.flush()) == 0
    assert sink.rows_pending == 1 and sink.write_errors == 1

    monkeypatch.undo()
    assert asyncio.run(sink.flush()) == 1
