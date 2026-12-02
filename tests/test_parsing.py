import pytest

from collector.parsing import UnknownStream, parse_message, stream_kind

KW = dict(ts_local=1_764_700_000_123_456, conn_id="c-1", recv_seq=7)


def test_stream_kind():
    assert stream_kind("btcusdt@bookTicker") == ("BTCUSDT", "bbo")
    assert stream_kind("btcusdt@aggTrade") == ("BTCUSDT", "trades")
    assert stream_kind("btcusdt@depth10@100ms") == ("BTCUSDT", "depth")
    with pytest.raises(UnknownStream):
        stream_kind("btcusdt@kline_1m")


def test_spot_book_ticker_has_no_exchange_time():
    data = {"u": 400900217, "s": "BTCUSDT", "b": "91000.10", "B": "1.5", "a": "91000.11", "A": "0.2"}
    table, row = parse_message("btcusdt@bookTicker", data, venue="binance_spot", **KW)
    assert table == "bbo"
    assert row["ts_exchange"] is None and row["ts_txn"] is None
    assert row["ts_local"] == KW["ts_local"]
    assert (row["bid_px"], row["bid_qty"], row["ask_px"], row["ask_qty"]) == (91000.10, 1.5, 91000.11, 0.2)
    assert row["update_id"] == 400900217 and row["symbol"] == "BTCUSDT"


def test_futures_book_ticker_times_converted_to_microseconds():
    data = {"e": "bookTicker", "u": 1, "E": 1764700000100, "T": 1764700000099, "s": "BTCUSDT",
            "b": "90990.0", "B": "3", "a": "90990.1", "A": "4"}
    _, row = parse_message("btcusdt@bookTicker", data, venue="binance_um", **KW)
    assert row["ts_exchange"] == 1764700000100_000
    assert row["ts_txn"] == 1764700000099_000


def test_agg_trade():
    data = {"e": "aggTrade", "E": 1764700000200, "s": "BTCUSDT", "a": 26129, "p": "91000.5",
            "q": "0.010", "f": 100, "l": 105, "T": 1764700000199, "m": True, "M": True}
    table, row = parse_message("btcusdt@aggTrade", data, venue="binance_spot", **KW)
    assert table == "trades"
    assert row["is_buyer_maker"] is True
    assert row["agg_id"] == 26129 and row["price"] == 91000.5 and row["qty"] == 0.01
    assert row["ts_trade"] == 1764700000199_000


def test_spot_partial_depth():
    data = {"lastUpdateId": 160, "bids": [["91000.1", "1"], ["91000.0", "2"]],
            "asks": [["91000.2", "3"], ["91000.3", "4"]]}
    table, row = parse_message("btcusdt@depth10@100ms", data, venue="binance_spot", **KW)
    assert table == "depth"
    assert row["update_id"] == 160 and row["ts_exchange"] is None
    assert row["bid_px"] == [91000.1, 91000.0] and row["ask_qty"] == [3.0, 4.0]


def test_futures_partial_depth():
    data = {"e": "depthUpdate", "E": 1764700000300, "T": 1764700000299, "s": "BTCUSDT",
            "U": 10, "u": 12, "pu": 9, "b": [["90990.0", "5"]], "a": [["90990.1", "6"]]}
    _, row = parse_message("btcusdt@depth10@100ms", data, venue="binance_um", **KW)
    assert (row["first_update_id"], row["update_id"], row["prev_update_id"]) == (10, 12, 9)
    assert row["ts_exchange"] == 1764700000300_000
