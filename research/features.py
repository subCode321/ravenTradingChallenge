"""Build the 1-second modelling grid: the features fixed in DECISIONS.md (entry 1) and both targets.

    python -m research.features                  # data/ -> data/features/
    python -m research.features --data D --out O

Information boundary: the row for second t is the prediction made at time t. Every feature
uses only records received before t (ts_local < t); the targets are the spot mid-price move
from t to t + 5 s and t + 30 s, in basis points, with mid at any time defined the same way.

Steps:
1. Per-second summaries from the raw tables, one UTC hour at a time so a laptop can do it:
   the last quote of the second (spot, Binance perp, Bybit perp), the spot order-flow
   imbalance summed over the second, spot taker volume, the last spot top-10 depth.
   Duplicate rows from overlapping connections are removed (by update_id / agg_id).
2. On the 1-second grid: quotes are carried forward at most 5 s; a second with no fresh
   spot, perp, Bybit or depth data after that is a gap. The rolling features are computed,
   and a row is kept only if the 300 s before it had no gap (the longest window) and, for
   each target, the h seconds after it had none.
3. Development rows (before 5 Dec 19:00 UTC) and holdout rows go to separate files (split.py).
   A development target that would look past the holdout start is blanked.
"""

from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .data import connect
from .split import (CAPTURE_END_S, CAPTURE_START_S, DEV_FILE, HOLDOUT_FILE, HOLDOUT_START_S,
                    HORIZONS)

log = logging.getLogger("features")

US = 1_000_000
MAX_FILL_S = 5           # carry a quote forward at most this long
LONGEST_WINDOW_S = 300   # rows need this much gap-free history
VOL_FLOOR_BP = 1.0       # ts_zscore's std floor

BASE = [
    "queue_imb", "depth_imb",
    "ofi_5", "ofi_30",
    "trade_flow_5", "trade_flow_30",
    "perp_move_1", "bybit_move_1",
    "perp_spot_gap",
    "spot_move_5", "spot_move_30",
    "ts_delta_10", "ts_delta_60", "ts_delta_300",
    "ts_zscore_10", "ts_zscore_60", "ts_zscore_300",
    "vol_30",
]
HANDMADE = ["queue_imb_cubed", "imb_per_move"]
# Raw per-second inputs for the sequence models of DECISIONS 4 (not model features in (a)-(d)).
RAW = ["spot_move_1", "perp_move_1", "bybit_move_1", "queue_imb"]
TARGETS = [f"y{h}" for h in HORIZONS]


# --------------------------------------------------------------------------- 1. per-second summaries

def _per_second(con, lo_us: int, hi_us: int) -> dict[str, pd.DataFrame]:
    """Summaries for seconds t with (t-1)*US <= ts_local < t*US, for records in [lo_us, hi_us)."""
    rng = f"ts_local >= {lo_us} AND ts_local < {hi_us} AND symbol = 'BTCUSDT'"
    sec = f"ts_local // {US} + 1"
    out = {}

    # Spot quotes and Cont-Kukanov-Stoikov order-flow imbalance, event by event in exchange
    # order (update_id), duplicates removed.
    out["spot"] = con.sql(f"""
        WITH q AS (
            SELECT * FROM bbo WHERE venue = 'binance_spot' AND {rng}
            QUALIFY row_number() OVER (PARTITION BY update_id ORDER BY ts_local) = 1),
        e AS (
            SELECT {sec} AS t, update_id, bid_px, bid_qty, ask_px, ask_qty,
                   lag(bid_px) OVER w AS pb, lag(bid_qty) OVER w AS qb,
                   lag(ask_px) OVER w AS pa, lag(ask_qty) OVER w AS qa
            FROM q WINDOW w AS (ORDER BY update_id))
        SELECT t,
               arg_max((bid_px + ask_px) / 2, update_id) AS mid,
               arg_max(bid_qty, update_id) AS bq,
               arg_max(ask_qty, update_id) AS aq,
               sum(CASE WHEN pb IS NULL THEN 0 ELSE
                     (CASE WHEN bid_px >= pb THEN bid_qty ELSE 0 END)
                   - (CASE WHEN bid_px <= pb THEN qb ELSE 0 END)
                   - (CASE WHEN ask_px <= pa THEN ask_qty ELSE 0 END)
                   + (CASE WHEN ask_px >= pa THEN qa ELSE 0 END) END) AS ofi
        FROM e GROUP BY t""").df()

    out["perp"] = con.sql(f"""
        SELECT {sec} AS t, arg_max((bid_px + ask_px) / 2, update_id) AS perp_mid
        FROM bbo WHERE venue = 'binance_um' AND {rng} GROUP BY t""").df()

    out["bybit"] = con.sql(f"""
        SELECT {sec} AS t, arg_max((bid_px + ask_px) / 2, ts_local) AS bybit_mid
        FROM bbo WHERE venue = 'bybit_linear' AND {rng} GROUP BY t""").df()

    out["depth"] = con.sql(f"""
        SELECT {sec} AS t,
               arg_max(list_sum(bid_qty[1:10]), update_id) AS bid10,
               arg_max(list_sum(ask_qty[1:10]), update_id) AS ask10
        FROM depth WHERE venue = 'binance_spot' AND {rng} GROUP BY t""").df()

    out["trades"] = con.sql(f"""
        WITH tr AS (
            SELECT * FROM trades WHERE venue = 'binance_spot' AND {rng}
            QUALIFY row_number() OVER (PARTITION BY agg_id ORDER BY ts_local) = 1)
        SELECT {sec} AS t,
               sum(CASE WHEN is_buyer_maker THEN -qty ELSE qty END) AS signed_vol,
               sum(qty) AS vol
        FROM tr GROUP BY t""").df()
    return out


def per_second(con, start_s: int, end_s: int, margin_s: int = 5) -> pd.DataFrame:
    """Per-second summaries for seconds start_s+1 .. end_s, built one hour at a time.

    Each hour is queried with a few seconds of overlap before it, so the first event of the
    hour has a predecessor for the order-flow calculation and a duplicate straddling the
    hour boundary is still caught; the overlap seconds are then dropped.
    """
    parts = []
    hour = start_s - start_s % 3600
    while hour < end_s:
        lo, hi = max(hour, start_s), min(hour + 3600, end_s)
        tic = time.time()
        s = _per_second(con, (lo - margin_s) * US, hi * US)
        g = pd.DataFrame(index=pd.RangeIndex(lo + 1, hi + 1, name="t"))
        for df in s.values():
            g = g.join(df.set_index("t"), how="left")
        parts.append(g)
        log.info("%s: %d s, %.1f s", pd.Timestamp(lo, unit="s"), len(g), time.time() - tic)
        hour += 3600
    return pd.concat(parts)


# --------------------------------------------------------------------------- 2. features on the grid

def _bp_move(x: pd.Series, w: int) -> pd.Series:
    return 1e4 * np.log(x / x.shift(w))


def build_grid(sec: pd.DataFrame) -> pd.DataFrame:
    """Features and targets from per-second summaries (index t, one row per second, no holes)."""
    if not (np.diff(sec.index.to_numpy()) == 1).all():
        raise ValueError("per-second index must be contiguous")
    quotes = ["mid", "bq", "aq", "perp_mid", "bybit_mid", "bid10", "ask10"]
    q = sec[quotes].ffill(limit=MAX_FILL_S)
    ok = q.notna().all(axis=1)

    g = pd.DataFrame(index=sec.index)
    log_mid = 1e4 * np.log(q.mid)                       # spot mid in bp, for moves and z-scores
    one_s = log_mid.diff()

    g["queue_imb"] = (q.bq - q.aq) / (q.bq + q.aq)
    g["depth_imb"] = (q.bid10 - q.ask10) / (q.bid10 + q.ask10)

    ofi = sec.ofi.fillna(0.0)
    best_depth = (q.bq + q.aq) / 2
    for w in (5, 30):
        g[f"ofi_{w}"] = ofi.rolling(w).sum() / best_depth.rolling(w).mean()

    sv, v = sec.signed_vol.fillna(0.0), sec.vol.fillna(0.0)
    for w in (5, 30):
        tot = v.rolling(w).sum()
        g[f"trade_flow_{w}"] = (sv.rolling(w).sum() / tot).where(tot > 0, 0.0)

    g["perp_move_1"] = _bp_move(q.perp_mid, 1)
    g["bybit_move_1"] = _bp_move(q.bybit_mid, 1)

    gap = 1e4 * np.log(q.perp_mid / q.mid)
    g["perp_spot_gap"] = gap - gap.rolling(300).mean()

    for w in (5, 30):
        g[f"spot_move_{w}"] = log_mid - log_mid.shift(w)
    for w in (10, 60, 300):
        g[f"ts_delta_{w}"] = log_mid - log_mid.shift(w)
        sd = log_mid.rolling(w).std(ddof=0).clip(lower=VOL_FLOOR_BP)
        g[f"ts_zscore_{w}"] = (log_mid - log_mid.rolling(w).mean()) / sd

    g["vol_30"] = np.sqrt((one_s ** 2).rolling(30).sum())
    g["spot_move_1"] = one_s

    g["queue_imb_cubed"] = g.queue_imb ** 3
    g["imb_per_move"] = g.queue_imb / (1 + g.vol_30)

    # A row needs LONGEST_WINDOW_S + 1 gap-free seconds up to and including t
    # (the 300 s move compares t with t - 300).
    okf = ok.astype(float)
    g["history_ok"] = okf.rolling(LONGEST_WINDOW_S + 1).sum() == LONGEST_WINDOW_S + 1
    for h in HORIZONS:
        g[f"y{h}"] = log_mid.shift(-h) - log_mid
        fwd_ok = okf[::-1].rolling(h + 1).sum()[::-1] == h + 1     # seconds t .. t+h all fine
        g.loc[~fwd_ok, f"y{h}"] = np.nan
    return g


# --------------------------------------------------------------------------- 3. split and write

def split_and_write(g: pd.DataFrame, out: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    cols = BASE + HANDMADE + ["spot_move_1"] + TARGETS
    g = g[g.history_ok & (g.index <= CAPTURE_END_S)][cols].astype("float32")
    g = g.dropna(subset=BASE + HANDMADE)
    g.index = g.index.astype("int64")
    for h in HORIZONS:
        g.loc[g.index + h > CAPTURE_END_S, f"y{h}"] = np.nan

    dev = g[g.index < HOLDOUT_START_S].copy()
    for h in HORIZONS:                                   # no development label from holdout prices
        dev.loc[dev.index + h > HOLDOUT_START_S, f"y{h}"] = np.nan
    hold = g[g.index >= HOLDOUT_START_S].copy()

    out.mkdir(parents=True, exist_ok=True)
    dev.reset_index().to_parquet(out / DEV_FILE, index=False)
    if len(hold):
        hold.reset_index().to_parquet(out / HOLDOUT_FILE, index=False)
    return dev, hold


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="data/features")
    ap.add_argument("--start", type=int, default=None, help="first second (UTC epoch), default: capture start")
    ap.add_argument("--end", type=int, default=None, help="last second (UTC epoch), default: capture end or last data")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    con, found = connect(args.data)
    missing = {"bbo", "trades", "depth"} - set(found)
    if missing:
        raise SystemExit(f"missing tables in {args.data}: {sorted(missing)}")
    first, last = con.execute("SELECT min(ts_local) // 1000000, max(ts_local) // 1000000 + 1 FROM bbo").fetchall()[0]
    start = args.start or max(int(first), CAPTURE_START_S)
    end = args.end or min(int(last), CAPTURE_END_S)
    log.info("building seconds %s .. %s", pd.Timestamp(start, unit="s"), pd.Timestamp(end, unit="s"))

    sec = per_second(con, start, end)
    g = build_grid(sec)
    dev, hold = split_and_write(g, Path(args.out))

    print(f"\nseconds on the grid: {len(g):,}")
    print(f"development rows:    {len(dev):,}  (y5 {dev.y5.notna().sum():,}, y30 {dev.y30.notna().sum():,})")
    print(f"holdout rows:        {len(hold):,}  (written separately, locked until freeze)")
    print(f"written to {args.out}")


if __name__ == "__main__":
    main()
