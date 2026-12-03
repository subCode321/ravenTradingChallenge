"""Check our live trade capture against Binance's public archive (data.binance.vision).

    python -m research.archive_check            # every UTC day we have captured trades for
    python -m research.archive_check --date 2026-12-03

Binance publishes every aggregate trade for each UTC day as a zip, usually the next day.
Aggregate-trade ids are consecutive, so comparing ids gives an exact, independent measure
of what our collector received:

  * missing     -- in the archive, inside our capture window, but never received live
  * unexpected  -- received live but not in the archive (should be zero)
  * mismatched  -- same id, different price / quantity / side / trade time (should be zero)

Only the part of each day inside our capture window is compared, so partial days are fine.
Downloads are verified against Binance's SHA-256 checksum and cached under archive/.

Archived trades fill gaps for descriptive work only: they were never received live, so they
have no ts_local and must not be used as real-time features (information boundary).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import urllib.error
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from .data import connect
from .quality import md_table, utc

BASE = "https://data.binance.vision/data"
MARKETS = {"binance_spot": "spot", "binance_um": "futures/um"}
COLUMNS = ["agg_id", "price", "qty", "first_trade_id", "last_trade_id", "time", "is_buyer_maker"]


def archive_url(venue: str, symbol: str, day: date) -> str:
    return f"{BASE}/{MARKETS[venue]}/daily/aggTrades/{symbol}/{symbol}-aggTrades-{day:%Y-%m-%d}.zip"


def http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "raven-btc-archive-check"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def download(venue: str, symbol: str, day: date, cache: Path,
             fetch: Callable[[str], bytes] = http_get) -> Path | None:
    """Download (or reuse) one verified daily zip. None if Binance hasn't published it yet."""
    url = archive_url(venue, symbol, day)
    path = cache / venue / Path(url).name
    if path.exists():
        return path
    try:
        blob = fetch(url)
        checksum = fetch(url + ".CHECKSUM").decode().split()[0]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    if hashlib.sha256(blob).hexdigest() != checksum:
        raise ValueError(f"checksum mismatch for {url}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(blob)
    return path


def read_archive(path: Path) -> pd.DataFrame:
    """Spot files have no header; futures files do. Spot times are in microseconds since
    2025, futures in milliseconds. Normalised to microseconds."""
    with zipfile.ZipFile(path) as zf:
        raw = zf.read(zf.namelist()[0])
    has_header = not raw[:1].isdigit()
    df = pd.read_csv(io.BytesIO(raw), header=0 if has_header else None)
    df = df.iloc[:, :7]
    df.columns = COLUMNS
    t = df.time.astype("int64")
    df["time_us"] = np.where(t > 10**14, t, t * 1000)
    df["is_buyer_maker"] = df.is_buyer_maker.astype(str).str.lower().isin(["true", "1"])
    return df


def compare_day(con, venue: str, symbol: str, day: date, arch: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    d0 = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp() * 1_000_000)
    d1 = d0 + 86_400_000_000
    ours = con.sql(f"""
        SELECT DISTINCT agg_id, price, qty, is_buyer_maker, ts_trade
        FROM trades WHERE venue = '{venue}' AND symbol = '{symbol}'
          AND ts_trade >= {d0} AND ts_trade < {d1}""").df()
    if ours.empty:
        return {}, pd.DataFrame()
    # Compare only inside our capture window for this day (by trade id).
    lo, hi = ours.agg_id.min(), ours.agg_id.max()
    a = arch[(arch.agg_id >= lo) & (arch.agg_id <= hi)]
    m = a.merge(ours, on="agg_id", how="outer", suffixes=("_arch", "_ours"), indicator=True)
    missing = m[m._merge == "left_only"]
    unexpected = m[m._merge == "right_only"]
    both = m[m._merge == "both"]
    mismatched = both[(both.price_arch != both.price_ours) | (both.qty_arch != both.qty_ours)
                      | (both.is_buyer_maker_arch != both.is_buyer_maker_ours)
                      | (both.time_us // 1000 != both.ts_trade // 1000)]
    row = {"venue": venue, "symbol": symbol, "day": f"{day}", "window_from": utc(a.time_us.min()),
           "window_to": utc(a.time_us.max()), "archive_trades": len(a), "received": len(both),
           "missing": len(missing), "unexpected": len(unexpected), "mismatched": len(mismatched),
           "received_pct": 100 * len(both) / max(len(a), 1)}
    # Contiguous runs of missing ids -> when we were blind.
    runs = pd.DataFrame()
    if len(missing):
        ms = missing.sort_values("agg_id")
        brk = (ms.agg_id.diff() != 1).cumsum()
        runs = ms.groupby(brk).agg(first_id=("agg_id", "min"), last_id=("agg_id", "max"),
                                   trades=("agg_id", "size"), t0=("time_us", "min"), t1=("time_us", "max"))
        runs["from_utc"] = runs.t0.map(utc)
        runs["to_utc"] = runs.t1.map(utc)
        runs.insert(0, "venue", venue)
        runs = runs.sort_values("trades", ascending=False)[["venue", "from_utc", "to_utc", "trades"]]
    return row, runs


def captured_days(con) -> list[date]:
    r = con.sql("SELECT min(ts_trade) AS lo, max(ts_trade) AS hi FROM trades").df().iloc[0]
    d0 = datetime.fromtimestamp(r.lo / 1e6, tz=timezone.utc).date()
    d1 = datetime.fromtimestamp(r.hi / 1e6, tz=timezone.utc).date()
    return [d0 + timedelta(days=i) for i in range((d1 - d0).days + 1)]


def run(data_dir: Path, cache: Path, days: list[date] | None, symbol: str = "BTCUSDT",
        fetch: Callable[[str], bytes] = http_get) -> str:
    con, tables = connect(data_dir)
    if "trades" not in tables:
        return "No captured trades found.\n"
    days = days or captured_days(con)
    summary, runs, notes = [], [], []
    for day in days:
        for venue in MARKETS:
            path = download(venue, symbol, day, cache, fetch)
            if path is None:
                notes.append(f"- {venue} {day}: not published yet (Binance posts each day after it ends).")
                continue
            row, r = compare_day(con, venue, symbol, day, read_archive(path))
            if row:
                summary.append(row)
                runs.append(r)
    out = ["# Live capture vs Binance archive (aggregate trades)\n\n"
           f"_Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by `python -m research.archive_check`._\n\n"
           "Exact, id-by-id comparison inside our capture window for each UTC day. `missing` trades "
           "happened but were never received live; `unexpected` and `mismatched` should be zero.\n\n",
           md_table(pd.DataFrame(summary))]
    allruns = pd.concat(runs, ignore_index=True) if runs else pd.DataFrame()
    out.append("\nWhen we were blind (runs of consecutive missing trades, largest first):\n\n"
               + md_table(allruns.head(20)))
    if notes:
        out.append("\n" + "\n".join(notes) + "\n")
    return "".join(out)


def main() -> None:
    p = argparse.ArgumentParser(description="Compare captured trades with data.binance.vision.")
    p.add_argument("--data", default="data")
    p.add_argument("--cache", default="archive")
    p.add_argument("--date", action="append", help="UTC day YYYY-MM-DD (repeatable); default: all captured days")
    p.add_argument("--out", default="reports/archive_check.md")
    args = p.parse_args()
    days = [date.fromisoformat(d) for d in args.date] if args.date else None
    report = run(Path(args.data), Path(args.cache), days)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(report)
    print(f"\nWritten to {out}")


if __name__ == "__main__":
    main()
