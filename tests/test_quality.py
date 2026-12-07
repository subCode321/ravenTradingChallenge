"""The data-quality checks must find problems we plant on purpose."""

import json

from collector.writer import ParquetSink
from research.data import connect
from research.quality import build_report, clock_offset, clock_summary, gaps, trade_id_gaps

US = 1_000_000
T0 = 1_796_266_800 * US   # 2026-12-03 03:00:00 UTC


def bbo(ts, uid, venue="binance_um", ex_offset_us=50_000):
    return {"ts_local": ts, "ts_exchange": ts - ex_offset_us, "ts_txn": None, "venue": venue,
            "symbol": "BTCUSDT", "update_id": uid, "bid_px": 100.0, "bid_qty": 1.0,
            "ask_px": 100.1, "ask_qty": 1.0, "conn_id": "c", "recv_seq": uid}


def trade(ts, agg_id):
    return {"ts_local": ts, "ts_exchange": ts, "ts_trade": ts, "venue": "binance_spot", "symbol": "BTCUSDT",
            "agg_id": agg_id, "first_trade_id": None, "last_trade_id": None, "price": 100.0, "qty": 1.0,
            "is_buyer_maker": False, "conn_id": "c", "recv_seq": agg_id}


def make_capture(tmp_path):
    sink = ParquetSink(tmp_path / "data")
    uid = 0
    for sec in range(600):
        if 300 <= sec < 330:          # planted 30 s outage
            continue
        for k in range(5):
            uid += 1
            # planted clock drift: our clock falls 1 ms further behind every 10 s
            sink.add("bbo", bbo(T0 + sec * US + k * 200_000, uid, ex_offset_us=50_000 - sec * 100))
    for i in range(1, 101):
        if i in (40, 41, 42):         # planted: three trades never received
            continue
        sink.add("trades", trade(T0 + i * US, 1000 + i))
    sink.add("trades", trade(T0 + 5 * US, 1005))    # planted duplicate
    sink.write_batches(sink._take())
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "events-2026-12-03.jsonl").write_text("\n".join(json.dumps(e) for e in [
        {"ts_utc": "2026-12-03T03:00:00+00:00", "event": "started"},
        {"ts_utc": "2026-12-03T03:05:00+00:00", "event": "disconnected", "conn_id": "um-1",
         "connection": "um", "reason": "stream went silent"},
    ]) + "\n")
    return tmp_path / "data", logs


def test_finds_planted_gap_missing_trades_and_drift(tmp_path):
    data, logs = make_capture(tmp_path)
    con, tables = connect(data)

    summary, detail = gaps(con, tables)
    perp = summary.set_index("stream").loc["perp BTC bbo"]
    assert perp.abnormal_gaps == 1 and perp.longest_gap_s == 30

    t_sum, holes = trade_id_gaps(con, data)
    assert int(t_sum.missing.iloc[0]) == 3
    assert int(holes.missing_ids.iloc[0]) == 3

    cs = clock_summary(clock_offset(con, minutes=1), minutes=1)
    assert -370 < cs["drift_ms_per_hour"] < -350     # planted: 1 ms per 10 s = -360 ms/hour

    report = build_report(data, logs)
    assert "stream went silent" in report
    assert "| trades | binance_spot | BTCUSDT | 98 | 1 |" in report      # the duplicate


def test_hour_by_hour_checks_stitch_across_hours(tmp_path):
    sink = ParquetSink(tmp_path / "data")
    ids = [i for i in range(1, 201) if i not in (100, 101)]      # hole of 2 right at the top of the hour
    for i in ids:
        sink.add("trades", trade(T0 + 3600 * US - 100 * US + i * US, 5000 + i))   # ids 1-99 before, 102+ after
    sink.add("trades", trade(T0 + 3600 * US + 150 * US, 5150))   # duplicate within the second hour
    sink.write_batches(sink._take())
    data = tmp_path / "data"
    con, tables = connect(data)
    t_sum, holes = trade_id_gaps(con, data)
    assert int(t_sum.received.iloc[0]) == 198 and int(t_sum.missing.iloc[0]) == 2
    assert len(holes) == 1 and int(holes.missing_ids.iloc[0]) == 2
    from research.quality import duplicates, hour_globs
    assert len(hour_globs(data, "trades")) == 2
    d = duplicates(con, tables, data)
    assert int(d.duplicate_rows.sum()) == 1 and int(d.rows.sum()) == 199


def test_book_checks_hour_by_hour(tmp_path):
    from research.quality import book_checks
    import pandas as pd
    sink = ParquetSink(tmp_path / "data")
    lv = lambda x: [x + k for k in range(10)]
    start = T0 + 3600 * US - 60 * US                                  # one minute before the top of the hour
    for i in range(120):                                              # one row per second for two minutes
        ts, uid = start + i * US, 10_000 + i
        valid = not (30 <= i < 40)                                    # 10 s invalid in the first hour
        sink.add("book", {"ts_local": ts, "ts_exchange": ts, "ts_txn": ts, "venue": "binance_spot", "symbol": "BTCUSDT",
                          "update_id": uid, "first_update_id": uid, "prev_update_id": uid - 1, "book_valid": valid,
                          "bid_px": lv(100.0), "bid_qty": lv(1.0), "ask_px": lv(200.0), "ask_qty": lv(1.0),
                          "conn_id": "c", "recv_seq": i})
        if i % 10 == 0:
            same = i != 50                                            # one snapshot disagrees
            sink.add("depth", {"ts_local": ts, "ts_exchange": ts, "ts_txn": ts, "venue": "binance_spot", "symbol": "BTCUSDT",
                               "update_id": uid, "first_update_id": None, "prev_update_id": None,
                               "bid_px": lv(100.0 if same else 99.0), "bid_qty": lv(1.0), "ask_px": lv(200.0),
                               "ask_qty": lv(1.0), "conn_id": "c", "recv_seq": i})
    sink.write_batches(sink._take())
    data = tmp_path / "data"
    con, tables = connect(data)
    bc = book_checks(con, tables, pd.DataFrame(columns=["event"]), data)
    v = bc["validity"].iloc[0]
    assert v.invalid_marks == 10 and abs(v.valid_hours * 3600 - 109) < 1e-6   # 119 s span, 10 s invalid, stitched across the hour
    d = bc["vs_depth10"].iloc[0]
    assert d.depth10_snapshots == 12 and d.same_update_id == 11 and d.identical_top10 == 10   # i=30 is invalid, i=50 differs
