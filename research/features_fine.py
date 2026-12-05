"""Sub-second inputs for model C (DECISIONS.md, entry 9): the last 2 s in 100 ms buckets.

    python -m research.features_fine                    # data/ -> data/features/features_fine_*.parquet
    python -m research.features_fine --end 1796322269   # same end as the first feature build

For prediction second t, bucket b covers [b*100 ms, (b+1)*100 ms) of local receive time, and the
row uses buckets 10t-20 .. 10t-1, i.e. records received in [t - 2 s, t): the same information
boundary as the per-second features. Per bucket (FINE):

  qi       spot queue imbalance at the best quote (last value in the bucket)
  di       spot top-10 depth imbalance (last value)
  dmid     change of the spot log mid over the bucket, bp
  spread   spot spread, bp (last value)
  ofi      Cont-Kukanov-Stoikov order-flow imbalance summed over the bucket / best-level depth
  flow     signed spot taker volume, sign(v) * log(1 + 100 |v|)
  dperp    change of the perp log mid over the bucket, bp

Quotes are carried forward at most 5 s (50 buckets). Output columns are b{j}_{name} for
j = 0 (oldest) .. 19 (latest), plus t. Development and holdout rows go to separate files,
keyed on the per-second feature files (only seconds that have a per-second row are written).
"""

from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .data import connect
from .split import CAPTURE_END_S, CAPTURE_START_S, DEV_FILE, HOLDOUT_FILE, HOLDOUT_START_S

log = logging.getLogger("features_fine")

BUCKET_US = 100_000
PER_SECOND = 10
WINDOW = 20                      # buckets per row (2 s)
MAX_FILL = 50                    # buckets (5 s)
FINE = ["qi", "di", "dmid", "spread", "ofi", "flow", "dperp"]
FINE_DEV, FINE_HOLDOUT = "features_fine_dev.parquet", "features_fine_holdout.parquet"


def fine_columns() -> list[str]:
    return [f"b{j}_{n}" for j in range(WINDOW) for n in FINE]


def _per_bucket(con, lo_us: int, hi_us: int) -> dict[str, pd.DataFrame]:
    rng = f"ts_local >= {lo_us} AND ts_local < {hi_us} AND symbol = 'BTCUSDT'"
    b = f"ts_local // {BUCKET_US}"
    out = {}
    out["spot"] = con.sql(f"""
        WITH q AS (
            SELECT * FROM bbo WHERE venue = 'binance_spot' AND {rng}
            QUALIFY row_number() OVER (PARTITION BY update_id ORDER BY ts_local) = 1),
        e AS (
            SELECT {b} AS b, update_id, bid_px, bid_qty, ask_px, ask_qty,
                   lag(bid_px) OVER w AS pb, lag(bid_qty) OVER w AS qb,
                   lag(ask_px) OVER w AS pa, lag(ask_qty) OVER w AS qa
            FROM q WINDOW w AS (ORDER BY update_id))
        SELECT b,
               arg_max(bid_px, update_id) AS bid, arg_max(ask_px, update_id) AS ask,
               arg_max(bid_qty, update_id) AS bq, arg_max(ask_qty, update_id) AS aq,
               sum(CASE WHEN pb IS NULL THEN 0 ELSE
                     (CASE WHEN bid_px >= pb THEN bid_qty ELSE 0 END)
                   - (CASE WHEN bid_px <= pb THEN qb ELSE 0 END)
                   - (CASE WHEN ask_px <= pa THEN ask_qty ELSE 0 END)
                   + (CASE WHEN ask_px >= pa THEN qa ELSE 0 END) END) AS ofi
        FROM e GROUP BY b""").df()
    out["perp"] = con.sql(f"""
        SELECT {b} AS b, arg_max((bid_px + ask_px) / 2, update_id) AS perp_mid
        FROM bbo WHERE venue = 'binance_um' AND {rng} GROUP BY b""").df()
    out["depth"] = con.sql(f"""
        SELECT {b} AS b, arg_max(list_sum(bid_qty[1:10]), update_id) AS bid10,
               arg_max(list_sum(ask_qty[1:10]), update_id) AS ask10
        FROM depth WHERE venue = 'binance_spot' AND {rng} GROUP BY b""").df()
    out["trades"] = con.sql(f"""
        WITH tr AS (
            SELECT * FROM trades WHERE venue = 'binance_spot' AND {rng}
            QUALIFY row_number() OVER (PARTITION BY agg_id ORDER BY ts_local) = 1)
        SELECT {b} AS b, sum(CASE WHEN is_buyer_maker THEN -qty ELSE qty END) AS signed_vol
        FROM tr GROUP BY b""").df()
    return out


def bucket_features(raw: pd.DataFrame) -> pd.DataFrame:
    """raw: per-bucket summaries on a contiguous bucket index -> the FINE features per bucket."""
    q = raw[["bid", "ask", "bq", "aq", "perp_mid", "bid10", "ask10"]].ffill(limit=MAX_FILL)
    mid = (q.bid + q.ask) / 2
    lmid, lperp = 1e4 * np.log(mid), 1e4 * np.log(q.perp_mid)
    depth = (q.bq + q.aq) / 2
    v = raw.signed_vol.fillna(0.0)
    return pd.DataFrame({
        "qi": (q.bq - q.aq) / (q.bq + q.aq),
        "di": (q.bid10 - q.ask10) / (q.bid10 + q.ask10),
        "dmid": lmid.diff(),
        "spread": 1e4 * (q.ask - q.bid) / mid,
        "ofi": raw.ofi.fillna(0.0) / depth,
        "flow": np.sign(v) * np.log1p(100 * v.abs()),
        "dperp": lperp.diff(),
    }, index=raw.index)


def windows(feat: pd.DataFrame, seconds: np.ndarray) -> np.ndarray:
    """(len(seconds), WINDOW * len(FINE)) array: buckets 10t-20 .. 10t-1 for each second t."""
    idx = seconds[:, None] * PER_SECOND - WINDOW + np.arange(WINDOW)[None, :]
    pos = idx - feat.index[0]
    ok = (pos >= 0) & (pos < len(feat))
    vals = feat[FINE].to_numpy(np.float64)
    out = np.full((len(seconds), WINDOW, len(FINE)), np.nan)
    out[ok] = vals[pos[ok]]
    return out.reshape(len(seconds), -1)


def build(con, seconds: np.ndarray, margin_s: int = 10) -> pd.DataFrame:
    """Fine windows for the given prediction seconds, processed one UTC hour at a time."""
    seconds = np.sort(seconds)
    parts = []
    for hour in np.unique(seconds - seconds % 3600):
        sec = seconds[(seconds >= hour) & (seconds < hour + 3600)]
        lo_s, hi_s = int(sec.min()) - 2 - margin_s - MAX_FILL // PER_SECOND, int(sec.max())
        tic = time.time()
        s = _per_bucket(con, lo_s * 1_000_000, hi_s * 1_000_000)
        grid = pd.DataFrame(index=pd.RangeIndex(lo_s * PER_SECOND, hi_s * PER_SECOND, name="b"))
        for df in s.values():
            grid = grid.join(df.set_index("b"), how="left")
        feat = bucket_features(grid)
        parts.append(pd.DataFrame(windows(feat, sec).astype("float32"), columns=fine_columns()).assign(t=sec))
        log.info("%s: %d rows, %.1f s", pd.Timestamp(int(hour), unit="s"), len(sec), time.time() - tic)
    return pd.concat(parts, ignore_index=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default="data")
    ap.add_argument("--features", default="data/features", help="where the per-second files are")
    ap.add_argument("--end", type=int, default=None, help="last second (default: capture end)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    con, _ = connect(args.data)
    end = min(args.end or CAPTURE_END_S, CAPTURE_END_S)
    out = Path(args.features)
    for name, fine_name in ((DEV_FILE, FINE_DEV), (HOLDOUT_FILE, FINE_HOLDOUT)):
        path = out / name
        if not path.exists():
            continue
        t = pd.read_parquet(path, columns=["t"])["t"].to_numpy()
        t = t[(t >= CAPTURE_START_S) & (t <= end)]
        if fine_name == FINE_HOLDOUT:
            assert (t >= HOLDOUT_START_S).all()
        if len(t) == 0:
            continue
        fine = build(con, t)
        fine.to_parquet(out / fine_name, index=False)
        bad = fine[fine_columns()].isna().any(axis=1).mean()
        print(f"{fine_name}: {len(fine):,} rows, {fine.shape[1] - 1} columns, rows with a gap: {100 * bad:.2f}%")


if __name__ == "__main__":
    main()
