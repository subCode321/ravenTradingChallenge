"""Arrow schemas for the three record types, following the brief's Appendix B.

All timestamps are integer microseconds since the Unix epoch, UTC.

* ts_local    -- our receive time, stamped before parsing. Never null.
* ts_exchange -- Binance event time ("E"). Nullable on purpose: spot bookTicker and spot
                 partial depth carry no exchange timestamp at all; for those, update_id is
                 the only exchange-side ordering.
* ts_txn / ts_trade -- Binance transaction/trade time ("T") where the stream has one.
* conn_id, recv_seq -- which connection delivered the row and in what order. Lets us
                 order rows with equal ts_local, find reconnect seams, and drop the
                 duplicates produced while two connections overlap.
"""

import pyarrow as pa

_common_tail = [
    pa.field("conn_id", pa.string(), nullable=False),
    pa.field("recv_seq", pa.int64(), nullable=False),
]

BBO = pa.schema([
    pa.field("ts_local", pa.int64(), nullable=False),
    pa.field("ts_exchange", pa.int64()),
    pa.field("ts_txn", pa.int64()),
    pa.field("venue", pa.string(), nullable=False),
    pa.field("symbol", pa.string(), nullable=False),
    pa.field("update_id", pa.int64(), nullable=False),
    pa.field("bid_px", pa.float64(), nullable=False),
    pa.field("bid_qty", pa.float64(), nullable=False),
    pa.field("ask_px", pa.float64(), nullable=False),
    pa.field("ask_qty", pa.float64(), nullable=False),
    *_common_tail,
])

TRADES = pa.schema([
    pa.field("ts_local", pa.int64(), nullable=False),
    pa.field("ts_exchange", pa.int64()),
    pa.field("ts_trade", pa.int64()),
    pa.field("venue", pa.string(), nullable=False),
    pa.field("symbol", pa.string(), nullable=False),
    pa.field("agg_id", pa.int64(), nullable=False),
    pa.field("first_trade_id", pa.int64()),
    pa.field("last_trade_id", pa.int64()),
    pa.field("price", pa.float64(), nullable=False),
    pa.field("qty", pa.float64(), nullable=False),
    pa.field("is_buyer_maker", pa.bool_(), nullable=False),  # True => seller was the aggressor
    *_common_tail,
])

_levels = pa.list_(pa.float64())

DEPTH = pa.schema([
    pa.field("ts_local", pa.int64(), nullable=False),
    pa.field("ts_exchange", pa.int64()),
    pa.field("ts_txn", pa.int64()),
    pa.field("venue", pa.string(), nullable=False),
    pa.field("symbol", pa.string(), nullable=False),
    pa.field("update_id", pa.int64(), nullable=False),
    pa.field("first_update_id", pa.int64()),  # futures only ("U")
    pa.field("prev_update_id", pa.int64()),   # futures only ("pu")
    pa.field("bid_px", _levels, nullable=False),   # best first
    pa.field("bid_qty", _levels, nullable=False),
    pa.field("ask_px", _levels, nullable=False),   # best first
    pa.field("ask_qty", _levels, nullable=False),
    *_common_tail,
])

# Top levels of our own locally maintained book (diff stream + REST snapshot, see book.py).
# One row per applied diff event while the book is valid. A row with book_valid=False and
# empty levels marks the moment the book stopped being trustworthy (missed event, crossed
# book, disconnect); it stays invalid until the next book_valid=True row.
BOOK = pa.schema([
    pa.field("ts_local", pa.int64(), nullable=False),
    pa.field("ts_exchange", pa.int64()),
    pa.field("ts_txn", pa.int64()),
    pa.field("venue", pa.string(), nullable=False),
    pa.field("symbol", pa.string(), nullable=False),
    pa.field("update_id", pa.int64()),
    pa.field("first_update_id", pa.int64()),
    pa.field("prev_update_id", pa.int64()),
    pa.field("book_valid", pa.bool_(), nullable=False),
    pa.field("bid_px", _levels, nullable=False),
    pa.field("bid_qty", _levels, nullable=False),
    pa.field("ask_px", _levels, nullable=False),
    pa.field("ask_qty", _levels, nullable=False),
    *_common_tail,
])

# Binance USD-M <sym>@markPrice@1s: mark/index price and funding, once a second.
MARK = pa.schema([
    pa.field("ts_local", pa.int64(), nullable=False),
    pa.field("ts_exchange", pa.int64()),
    pa.field("venue", pa.string(), nullable=False),
    pa.field("symbol", pa.string(), nullable=False),
    pa.field("mark_px", pa.float64(), nullable=False),
    pa.field("index_px", pa.float64()),
    pa.field("est_settle_px", pa.float64()),
    pa.field("funding_rate", pa.float64()),
    pa.field("next_funding_time", pa.int64()),   # µs UTC
    *_common_tail,
])

# Binance USD-M <sym>@forceOrder. NB: a SAMPLE, not every liquidation -- Binance pushes at
# most one liquidation per symbol per 1000 ms (the largest in that window).
LIQUIDATIONS = pa.schema([
    pa.field("ts_local", pa.int64(), nullable=False),
    pa.field("ts_exchange", pa.int64()),
    pa.field("ts_trade", pa.int64()),
    pa.field("venue", pa.string(), nullable=False),
    pa.field("symbol", pa.string(), nullable=False),
    pa.field("side", pa.string(), nullable=False),        # SELL = a long was liquidated
    pa.field("order_type", pa.string()),
    pa.field("time_in_force", pa.string()),
    pa.field("orig_qty", pa.float64()),
    pa.field("price", pa.float64()),
    pa.field("avg_price", pa.float64()),
    pa.field("status", pa.string()),
    pa.field("last_filled_qty", pa.float64()),
    pa.field("filled_qty", pa.float64()),
    *_common_tail,
])

# Bybit publicTrade. Separate from Binance `trades` because Bybit trade ids are strings
# (UUID-style on derivatives); is_buyer_maker is derived so the two are comparable.
TRADES_BYBIT = pa.schema([
    pa.field("ts_local", pa.int64(), nullable=False),
    pa.field("ts_exchange", pa.int64()),                  # message "ts"
    pa.field("ts_trade", pa.int64()),                     # fill time "T"
    pa.field("venue", pa.string(), nullable=False),
    pa.field("symbol", pa.string(), nullable=False),
    pa.field("trade_id", pa.string(), nullable=False),
    pa.field("seq", pa.int64()),
    pa.field("price", pa.float64(), nullable=False),
    pa.field("qty", pa.float64(), nullable=False),
    pa.field("is_buyer_maker", pa.bool_(), nullable=False),   # taker side "Sell"
    pa.field("is_block_trade", pa.bool_()),
    *_common_tail,
])

SCHEMAS = {"bbo": BBO, "trades": TRADES, "depth": DEPTH, "book": BOOK, "mark": MARK,
           "liquidations": LIQUIDATIONS, "trades_bybit": TRADES_BYBIT}
