"""Turn one Binance combined-stream message into one row.

Pure functions, no I/O, so they are easy to test against captured examples.

Payload formats (Binance docs, checked 2 Dec 2026):

* spot   <sym>@bookTicker      {u, s, b, B, a, A}                      -- no event time
* futures <sym>@bookTicker     {e, u, E, T, s, b, B, a, A}
* spot/fut <sym>@aggTrade      {e, E, s, a, p, q, f, l, T, m, ...}
* spot   <sym>@depth10@100ms   {lastUpdateId, bids, asks}              -- no timestamp at all
* futures <sym>@depth10@100ms  {e, E, T, s, U, u, pu, b, a}
"""

from __future__ import annotations

from typing import Any


class UnknownStream(ValueError):
    pass


def _us(ms: Any) -> int | None:
    """Binance milliseconds -> microseconds (None stays None)."""
    return None if ms is None else int(ms) * 1000


def _f(x: Any) -> float | None:
    return None if x is None or x == "" else float(x)


def _levels(levels: list[list[str]]) -> tuple[list[float], list[float]]:
    px = [float(p) for p, _ in levels]
    qty = [float(q) for _, q in levels]
    return px, qty


def stream_kind(stream: str) -> tuple[str, str]:
    """'btcusdt@depth10@100ms' -> ('BTCUSDT', 'depth')."""
    sym, _, rest = stream.partition("@")
    if not rest:
        raise UnknownStream(stream)
    if rest == "bookTicker":
        return sym.upper(), "bbo"
    if rest == "aggTrade":
        return sym.upper(), "trades"
    if rest.startswith("markPrice"):
        return sym.upper(), "mark"
    if rest == "forceOrder":
        return sym.upper(), "liquidations"
    if rest == "depth" or rest.startswith("depth@"):
        return sym.upper(), "book"      # diff stream: handled by book.py, not parse_message
    if rest.startswith("depth"):
        return sym.upper(), "depth"     # partial snapshot, e.g. depth10@100ms
    raise UnknownStream(stream)


def parse_message(
    stream: str,
    data: dict[str, Any],
    *,
    venue: str,
    ts_local: int,
    conn_id: str,
    recv_seq: int,
) -> tuple[str, dict[str, Any]]:
    """Return (table_name, row) for one message. Raises UnknownStream / KeyError on bad input."""
    symbol, table = stream_kind(stream)
    if table == "book":
        raise UnknownStream(f"{stream} is a diff-depth stream; route it to a BookTracker")
    tail = {"conn_id": conn_id, "recv_seq": recv_seq}

    if table == "bbo":
        return table, {
            "ts_local": ts_local,
            "ts_exchange": _us(data.get("E")),
            "ts_txn": _us(data.get("T")),
            "venue": venue,
            "symbol": symbol,
            "update_id": int(data["u"]),
            "bid_px": float(data["b"]),
            "bid_qty": float(data["B"]),
            "ask_px": float(data["a"]),
            "ask_qty": float(data["A"]),
            **tail,
        }

    if table == "trades":
        return table, {
            "ts_local": ts_local,
            "ts_exchange": _us(data.get("E")),
            "ts_trade": _us(data.get("T")),
            "venue": venue,
            "symbol": symbol,
            "agg_id": int(data["a"]),
            "first_trade_id": data.get("f"),
            "last_trade_id": data.get("l"),
            "price": float(data["p"]),
            "qty": float(data["q"]),
            "is_buyer_maker": bool(data["m"]),
            **tail,
        }

    if table == "mark":
        return table, {
            "ts_local": ts_local,
            "ts_exchange": _us(data.get("E")),
            "venue": venue,
            "symbol": symbol,
            "mark_px": float(data["p"]),
            "index_px": _f(data.get("i")),
            "est_settle_px": _f(data.get("P")),
            "funding_rate": _f(data.get("r")),
            "next_funding_time": _us(data.get("T")) or None,
            **tail,
        }

    if table == "liquidations":
        o = data["o"]
        return table, {
            "ts_local": ts_local,
            "ts_exchange": _us(data.get("E")),
            "ts_trade": _us(o.get("T")),
            "venue": venue,
            "symbol": symbol,
            "side": o["S"],
            "order_type": o.get("o"),
            "time_in_force": o.get("f"),
            "orig_qty": _f(o.get("q")),
            "price": _f(o.get("p")),
            "avg_price": _f(o.get("ap")),
            "status": o.get("X"),
            "last_filled_qty": _f(o.get("l")),
            "filled_qty": _f(o.get("z")),
            **tail,
        }

    # depth: spot uses lastUpdateId/bids/asks, futures uses u/b/a
    if "lastUpdateId" in data:
        update_id = int(data["lastUpdateId"])
        bids, asks = data["bids"], data["asks"]
    else:
        update_id = int(data["u"])
        bids, asks = data["b"], data["a"]
    bid_px, bid_qty = _levels(bids)
    ask_px, ask_qty = _levels(asks)
    return table, {
        "ts_local": ts_local,
        "ts_exchange": _us(data.get("E")),
        "ts_txn": _us(data.get("T")),
        "venue": venue,
        "symbol": symbol,
        "update_id": update_id,
        "first_update_id": data.get("U"),
        "prev_update_id": data.get("pu"),
        "bid_px": bid_px,
        "bid_qty": bid_qty,
        "ask_px": ask_px,
        "ask_qty": ask_qty,
        **tail,
    }


# ---------------------------------------------------------------------------- Bybit v5
#
# Messages look like {"topic": ..., "type": "snapshot"|"delta", "ts": ms, "data": ..., "cts": ms}.
# * orderbook.1.<SYM>: level 1 is always a full snapshot (Bybit docs), so each message is
#   one BBO row. data.u is the update id (it resets to 1 if Bybit restarts the service).
# * publicTrade.<SYM>: data is a list of trades (up to 1024 per message).


def parse_bybit(
    msg: dict[str, Any], *, venue: str, ts_local: int, conn_id: str, recv_seq: int,
) -> list[tuple[str, dict[str, Any]]]:
    topic = msg["topic"]
    kind, _, symbol = topic.rpartition(".")
    tail = {"conn_id": conn_id, "recv_seq": recv_seq}
    data = msg["data"]

    if kind == "orderbook.1":
        if not data.get("b") or not data.get("a"):
            return []   # one side empty: no BBO to record
        (bp, bq), (ap, aq) = data["b"][0], data["a"][0]
        return [("bbo", {
            "ts_local": ts_local,
            "ts_exchange": _us(msg.get("ts")),
            "ts_txn": _us(msg.get("cts")),
            "venue": venue,
            "symbol": symbol,
            "update_id": int(data["u"]),
            "bid_px": float(bp), "bid_qty": float(bq),
            "ask_px": float(ap), "ask_qty": float(aq),
            **tail,
        })]

    if kind == "publicTrade":
        rows = []
        for t in data:
            rows.append(("trades_bybit", {
                "ts_local": ts_local,
                "ts_exchange": _us(msg.get("ts")),
                "ts_trade": _us(t.get("T")),
                "venue": venue,
                "symbol": t.get("s", symbol),
                "trade_id": str(t["i"]),
                "seq": t.get("seq"),
                "price": float(t["p"]),
                "qty": float(t["v"]),
                "is_buyer_maker": t["S"] == "Sell",
                "is_block_trade": t.get("BT"),
                **tail,
            }))
        return rows

    raise UnknownStream(topic)
