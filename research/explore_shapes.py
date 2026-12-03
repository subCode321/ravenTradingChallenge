"""Is the queue-imbalance relationship a straight line or a curve, and is that stable?

    python -m research.explore_shapes                      # every complete hour captured so far
    python -m research.explore_shapes --until 2026-12-05T12  # only hours before this UTC time

Exploration for forming the research hypothesis, run before any modelling. Use only data
well before the holdout (the final 20% of the capture); `--until` makes that explicit.

For every complete UTC hour it builds the 1-second grid (spot mid, queue imbalance at the
best quote, perp's last-second move), the 5 s and 30 s targets, and asks, out of sample:

    does a curve (cubic in queue imbalance) beat a straight line?
    does letting the slope depend on queue size (an interaction) beat a single slope?

Out of sample: fit on one half of the hour, score on the other half, then swap. Training
rows whose label window reaches into the scoring half are dropped (a purge), so overlapping
labels can't leak. Scores are R^2 against predicting zero, as in brief section 5.1.

Writes small JSON files ({rows, meta}) to reports/explore/ for the dashboard, plus a
printed summary. The raw data never leaves the laptop.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .data import connect

US = 1_000_000
HORIZONS = (5, 30)
MAX_FILL_S = 5          # carry a quote forward at most this long; longer gaps stay empty
EDGES = np.linspace(-1, 1, 11)   # fixed queue-imbalance bins, so no bin edge peeks at the data


# --------------------------------------------------------------------------- 1-second grid

def second_grid(con, until_us: int | None) -> pd.DataFrame:
    """Last quote received by the end of each second (ts_local < t), spot and perp."""
    cut = f"AND ts_local < {until_us}" if until_us else ""

    def last(venue: str) -> pd.DataFrame:
        return con.sql(f"""
            SELECT ts_local // {US} + 1 AS t, arg_max((bid_px + ask_px) / 2, ts_local) AS mid,
                   arg_max(bid_qty, ts_local) AS bq, arg_max(ask_qty, ts_local) AS aq
            FROM bbo WHERE venue = '{venue}' AND symbol = 'BTCUSDT' {cut}
            GROUP BY 1""").df().set_index("t").sort_index()

    spot, perp = last("binance_spot"), last("binance_um")
    idx = pd.RangeIndex(spot.index.min(), spot.index.max() + 1)
    spot = spot.reindex(idx).ffill(limit=MAX_FILL_S)
    perp = perp.reindex(idx).ffill(limit=MAX_FILL_S)
    g = pd.DataFrame(index=idx)
    g["mid"] = spot.mid
    g["qi"] = (spot.bq - spot.aq) / (spot.bq + spot.aq)
    g["size"] = spot.bq + spot.aq
    g["perp_ret1"] = 1e4 * np.log(perp.mid / perp.mid.shift(1))
    for h in HORIZONS:
        g[f"y{h}"] = 1e4 * np.log(g.mid.shift(-h) / g.mid)
    return g


# --------------------------------------------------------------------------- models

def r2_zero(y: np.ndarray, yhat: np.ndarray) -> float:
    return float(1 - np.sum((y - yhat) ** 2) / np.sum(y ** 2))


def design(d: pd.DataFrame, kind: str, small_cut: float | None = None) -> np.ndarray:
    q = d.qi.to_numpy()
    one = np.ones_like(q)
    if kind == "line":
        return np.column_stack([one, q])
    if kind == "curve":                       # cubic: can bend at the extremes
        return np.column_stack([one, q, q ** 2, q ** 3])
    if kind == "interaction":                 # slope allowed to differ for small queues
        small = (d["size"].to_numpy() <= small_cut).astype(float)
        return np.column_stack([one, q, small, q * small])
    raise ValueError(kind)


def out_of_sample(hour: pd.DataFrame, y: str, h: int) -> dict[str, float]:
    """Two-fold by time within the hour, with a purge of h seconds before each test half."""
    t = hour.index.to_numpy()
    mid = t[0] + (t[-1] - t[0] + 1) // 2
    halves = [(t < mid - h, t >= mid), (t >= mid + h, t < mid)]   # (train, test), both ways
    scores = {k: [] for k in ("line", "curve", "interaction")}
    for train, test in halves:
        a, b = hour[train], hour[test]
        if len(a) < 300 or len(b) < 300:
            return {}
        cut = float(a["size"].median())       # threshold learned on the training half only
        for kind in scores:
            Xa, Xb = design(a, kind, cut), design(b, kind, cut)
            beta, *_ = np.linalg.lstsq(Xa, a[y].to_numpy(), rcond=None)
            scores[kind].append(r2_zero(b[y].to_numpy(), Xb @ beta))
    return {k: float(np.mean(v)) for k, v in scores.items()}


def binned(d: pd.DataFrame, y: str) -> pd.DataFrame:
    b = pd.cut(d.qi, EDGES, labels=False, include_lowest=True)
    g = d.groupby(b).agg(queue_imbalance=("qi", "mean"), mean_move_bp=(y, "mean"),
                         n=(y, "size"), sd=(y, "std"))
    g["stderr_bp"] = g.sd / np.sqrt(g.n)
    return g.drop(columns="sd").reset_index(drop=True)


# --------------------------------------------------------------------------- per hour

def per_hour(g: pd.DataFrame, min_rows: int = 3000) -> tuple[pd.DataFrame, pd.DataFrame]:
    g = g.dropna(subset=["qi", "size", "perp_ret1"])
    g = g.assign(hour=g.index // 3600 * 3600)
    stats, curves = [], []
    for hour_s, d in g.groupby("hour"):
        row = {"hour_utc": datetime.fromtimestamp(hour_s, tz=timezone.utc).strftime("%Y-%m-%d %H:00")}
        for h in HORIZONS:
            y = f"y{h}"
            dh = d.dropna(subset=[y])
            if len(dh) < min_rows:
                row = None
                break
            oos = out_of_sample(dh, y, h)
            if not oos:
                row = None
                break
            row.update({
                f"n_{h}s": len(dh),
                f"std_{h}s_bp": dh[y].std(),
                f"zero_{h}s_pct": 100 * (dh[y] == 0).mean(),
                f"qi_corr_{h}s": dh.qi.corr(dh[y]),
                f"perp_corr_{h}s": dh.perp_ret1.corr(dh[y]),
                f"r2_line_{h}s_pct": 100 * oos["line"],
                f"r2_curve_{h}s_pct": 100 * oos["curve"],
                f"r2_interaction_{h}s_pct": 100 * oos["interaction"],
                f"curve_gain_{h}s_pct": 100 * (oos["curve"] - oos["line"]),
                f"interaction_gain_{h}s_pct": 100 * (oos["interaction"] - oos["line"]),
            })
            c = binned(dh, y)
            c.insert(0, "horizon_s", h)
            c.insert(0, "hour_utc", row["hour_utc"])
            curves.append(c)
        if row:
            stats.append(row)
    curves_df = pd.concat(curves, ignore_index=True) if curves else pd.DataFrame()
    if len(stats):
        keep = set(pd.DataFrame(stats).hour_utc)
        curves_df = curves_df[curves_df.hour_utc.isin(keep)]
    return pd.DataFrame(stats), curves_df


def pooled(g: pd.DataFrame) -> pd.DataFrame:
    out = []
    for h in HORIZONS:
        d = g.dropna(subset=["qi", f"y{h}"])
        c = binned(d, f"y{h}")
        c.insert(0, "horizon_s", h)
        out.append(c)
    return pd.concat(out, ignore_index=True)


# --------------------------------------------------------------------------- output

def write_json(path: Path, df: pd.DataFrame, what: str, data_desc: str) -> None:
    code = Path(__file__).read_text(encoding="utf-8")
    meta = [{"label": "What", "value": what}, {"label": "Input", "value": data_desc},
            {"label": "explore_shapes.py", "value": code, "type": "code", "lang": "python"}]
    rows = json.loads(df.round(5).to_json(orient="records"))
    path.write_text(json.dumps({"rows": rows, "meta": meta}), encoding="utf-8")


def summarise(stats: pd.DataFrame) -> str:
    lines = [f"{len(stats)} complete hours analysed "
             f"({stats.hour_utc.iloc[0]} to {stats.hour_utc.iloc[-1]} UTC)." if len(stats) else "No complete hours."]
    for h in HORIZONS:
        if not len(stats):
            break
        cg, ig = stats[f"curve_gain_{h}s_pct"], stats[f"interaction_gain_{h}s_pct"]
        lines.append(
            f"{h:>2} s: queue-imbalance correlation median {stats[f'qi_corr_{h}s'].median():.3f} "
            f"(range {stats[f'qi_corr_{h}s'].min():.3f} to {stats[f'qi_corr_{h}s'].max():.3f}); "
            f"straight line R2 median {stats[f'r2_line_{h}s_pct'].median():.2f}%; "
            f"curve beats line out of sample in {100 * (cg > 0).mean():.0f}% of hours "
            f"(median gain {cg.median():+.3f} pts); interaction beats line in {100 * (ig > 0).mean():.0f}% "
            f"(median gain {ig.median():+.3f} pts).")
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", default="data")
    p.add_argument("--until", help="ignore data at or after this UTC time, e.g. 2026-12-05T12")
    p.add_argument("--out", default="reports/explore")
    args = p.parse_args()

    until_us = None
    if args.until:
        until_us = int(datetime.strptime(args.until, "%Y-%m-%dT%H").replace(tzinfo=timezone.utc).timestamp() * US)
    con, tables = connect(args.data)
    if "bbo" not in tables:
        raise SystemExit(f"no bbo data under {args.data}")
    g = second_grid(con, until_us)
    stats, curves = per_hour(g)
    pool = pooled(g)
    start = datetime.fromtimestamp(int(g.index.min()), tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
    end = datetime.fromtimestamp(int(g.index.max()), tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
    desc = f"Live capture, Binance BTCUSDT spot and perp quotes, {start} to {end} UTC"

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "hourly_stats.json", stats, "One row per complete UTC hour: move sizes, correlations and "
               "out-of-sample R^2 (vs zero) of a straight line, a cubic curve and a queue-size interaction", desc)
    write_json(out / "curves_by_hour.json", curves, "Average next move by queue-imbalance bin (10 fixed bins), "
               "for every hour and both horizons", desc)
    write_json(out / "curves_pooled.json", pool, "Average next move by queue-imbalance bin over all hours", desc)
    summary = summarise(stats)
    (out / "summary.txt").write_text(summary + "\n", encoding="utf-8")
    print(summary)
    print(f"\nWrote {out}/hourly_stats.json, curves_by_hour.json, curves_pooled.json, summary.txt")


if __name__ == "__main__":
    main()
