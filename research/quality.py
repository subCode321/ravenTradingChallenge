"""Data-quality report for the captured data (brief §2.6, Appendix C step 3).

    python -m research.quality                 # reads data/ and logs/, writes reports/data_quality.md

Everything is computed with DuckDB straight from the Parquet files, so it runs over days of
data on a laptop. Sections:

  1. Coverage            rows, time span and rate per table / venue / symbol
  2. Collector sessions  process starts/stops, disconnects with reasons, restarts
  3. Gaps                seconds with no messages on streams that should never be silent
  4. Duplicates & ids    duplicate rows (e.g. from overlapping connections); missing
                         Binance aggregate-trade ids (they are consecutive, so any hole is
                         a trade we did not receive)
  5. Book sanity         crossed / locked / non-positive quotes; local order book validity,
                         self-checks, and agreement with Binance's own depth snapshots
  6. Clock               our clock's offset against exchange time, tracked over the capture
  7. Cross-venue         Bybit vs Binance and spot vs perp mid-price differences
  8. Liquidations & funding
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


# ------------------------------------------------------------------ formatting helpers

def utc(us: float | int | None) -> str:
    if us is None or pd.isna(us):
        return "-"
    return datetime.fromtimestamp(us / US, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def md_table(df: pd.DataFrame, floatfmt: str = "{:,.2f}") -> str:
    if df is None or df.empty:
        return "_none_\n"

    def fmt(v):
        if isinstance(v, (float, np.floating)):
            return "-" if pd.isna(v) else floatfmt.format(v)
        if isinstance(v, (int, np.integer)):
            return f"{v:,}"
        return str(v)

    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(fmt(v) for v in row) + " |")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ per-hour reading

def hour_globs(data_dir: Path, table: str) -> list[tuple[str, str]]:
    """The collector writes <table>/<venue>/<symbol>/<YYYY-MM-DD>/<HH>/part-*.parquet. Heavy
    checks read one hour at a time and add the results up, so memory stays small however
    long the capture is. Returns [(hour label, glob)] in time order."""
    root = Path(data_dir) / table
    hours = sorted({(q.parent.name, q.name) for q in root.glob("*/*/*/*") if q.is_dir()})
    return [(f"{d} {h}", root.as_posix() + f"/*/*/{d}/{h}/*.parquet") for d, h in hours]


def progress(msg: str) -> None:
    """Progress on stderr, so the report printed at the end stays clean."""
    import sys, time
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


def read_hour(glob: str) -> str:
    return f"read_parquet('{glob}', union_by_name = true)"


# ------------------------------------------------------------------ 1. coverage

def coverage(con, tables) -> pd.DataFrame:
    parts = []
    for t in tables:
        parts.append(con.sql(f"""
            SELECT '{t}' AS "table", venue, symbol, count(*) AS rows,
                   min(ts_local) AS first_us, max(ts_local) AS last_us
            FROM {t} GROUP BY ALL""").df())
    df = pd.concat(parts, ignore_index=True)
    df["hours"] = (df.last_us - df.first_us) / US / 3600
    df["rows_per_s"] = df.rows / (df.hours * 3600).clip(lower=1)
    df["first_utc"] = df.first_us.map(utc)
    df["last_utc"] = df.last_us.map(utc)
    return df.sort_values(["table", "venue", "symbol"])[
        ["table", "venue", "symbol", "rows", "first_utc", "last_utc", "hours", "rows_per_s"]]


# ------------------------------------------------------------------ 2. sessions (event logs)

def read_events(logs_dir: Path) -> pd.DataFrame:
    recs = []
    for f in sorted(logs_dir.rglob("events-*.jsonl")):
        process = f.parent.name if f.parent != logs_dir else "main"
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            r["process"] = process
            recs.append(r)
    if not recs:
        return pd.DataFrame(columns=["ts_utc", "event", "process"])
    ev = pd.DataFrame(recs)
    ev["ts"] = pd.to_datetime(ev.ts_utc, utc=True, format="ISO8601")
    return ev.sort_values("ts").reset_index(drop=True)


def sessions(ev: pd.DataFrame, logs_dir: Path) -> dict[str, pd.DataFrame | list[str]]:
    keep = ["started", "stopped", "disconnected", "rotated", "subscribe_failed"]
    lifecycle = ev[ev.event.isin(keep)].copy()
    cols = [c for c in ["ts_utc", "process", "event", "conn_id", "connection", "reason", "messages"]
            if c in lifecycle.columns]
    restarts = []
    rl = logs_dir / "restarts.log"
    if rl.exists():
        restarts = rl.read_text(encoding="utf-8").splitlines()
    return {"lifecycle": lifecycle[cols], "restarts": restarts}


# ------------------------------------------------------------------ 3. gaps

def silent_seconds(con, table: str, where: str, min_gap_s: int) -> tuple[pd.DataFrame, dict]:
    """Runs of >= min_gap_s consecutive seconds with no rows. Uses per-second counts (a
    hash aggregate, cheap even over hundreds of millions of rows)."""
    secs = con.sql(f"SELECT DISTINCT ts_local // {US} AS s FROM {table} WHERE {where} ORDER BY s").df().s.to_numpy()
    # a run of more than min_gap_s silent seconds counts as a gap
    if len(secs) == 0:
        return pd.DataFrame(), {"span_s": 0, "silent_s": 0}
    d = np.diff(secs)
    idx = np.nonzero(d - 1 > min_gap_s)[0]
    gaps = pd.DataFrame({"from_utc": [utc((secs[i] + 1) * US) for i in idx],
                         "to_utc": [utc(secs[i + 1] * US) for i in idx],
                         "silent_s": d[idx] - 1})
    span = int(secs[-1] - secs[0] + 1)
    silent_total = int((d[d > 1] - 1).sum())
    return gaps.sort_values("silent_s", ascending=False), {"span_s": span, "silent_s": silent_total,
                                                          "covered_pct": 100 * (1 - silent_total / span)}


# (label, table, filter, longest normal silence in seconds). Binance streams tick many
# times a second. Bybit's level-1 book only pushes on a change, re-sending the snapshot
# after 3 s without one, so silences of up to 3 s there are the feed's normal behaviour.
STREAMS_THAT_NEVER_SLEEP = [
    ("spot BTC bbo", "bbo", "venue='binance_spot' AND symbol='BTCUSDT'", 1),
    ("perp BTC bbo", "bbo", "venue='binance_um' AND symbol='BTCUSDT'", 1),
    ("spot BTC depth10", "depth", "venue='binance_spot' AND symbol='BTCUSDT'", 1),
    ("perp BTC depth10", "depth", "venue='binance_um' AND symbol='BTCUSDT'", 1),
    ("spot BTC local book (valid)", "book", "venue='binance_spot' AND book_valid", 1),
    ("perp BTC local book (valid)", "book", "venue='binance_um' AND book_valid", 1),
    ("perp BTC mark price", "mark", "symbol='BTCUSDT'", 1),
    ("spot ETH bbo", "bbo", "venue='binance_spot' AND symbol='ETHUSDT'", 1),
    ("perp ETH bbo", "bbo", "venue='binance_um' AND symbol='ETHUSDT'", 1),
    ("Bybit spot BTC bbo", "bbo", "venue='bybit_spot'", 3),
    ("Bybit perp BTC bbo", "bbo", "venue='bybit_linear'", 3),
]


def gaps(con, tables):
    summary, detail = [], {}
    for label, table, where, normal_s in STREAMS_THAT_NEVER_SLEEP:
        if table not in tables:
            continue
        g, s = silent_seconds(con, table, where, normal_s)
        if not s["span_s"]:
            continue
        summary.append({"stream": label, "span_h": s["span_s"] / 3600, "normal_silence_s": normal_s,
                        "abnormal_gaps": len(g), "longest_gap_s": int(g.silent_s.max()) if len(g) else 0,
                        "silent_s_total": s["silent_s"], "coverage_pct": s["covered_pct"]})
        detail[label] = g.head(10)
    return pd.DataFrame(summary), detail


# ------------------------------------------------------------------ 4. duplicates & trade ids

def duplicates(con, tables, data_dir: Path) -> pd.DataFrame:
    """Rows sharing an id with another row. Counted within each hour folder: two copies of one
    message arrive milliseconds apart, so both land in the same hour folder (except a pair
    that straddles the top of an hour)."""
    keys = {"bbo": "update_id", "trades": "agg_id", "depth": "update_id",
            "trades_bybit": "trade_id", "book": "update_id"}
    parts = []
    for t, k in keys.items():
        if t not in tables:
            continue
        valid = "WHERE book_valid" if t == "book" else ""
        hg = hour_globs(data_dir, t)
        for i, (label, g) in enumerate(hg):
            if i % 12 == 0:
                progress(f"  duplicates in {t}: hour {i + 1}/{len(hg)} ({label}:00 UTC)")
            parts.append(con.sql(f"""
                SELECT '{t}' AS "table", venue, symbol, count(*) AS rows,
                       count(*) - count(DISTINCT {k}) AS duplicate_rows
                FROM {read_hour(g)} {valid} GROUP BY ALL""").df())
    if not parts:
        return pd.DataFrame()
    return (pd.concat(parts, ignore_index=True).groupby(["table", "venue", "symbol"], as_index=False)
            [["rows", "duplicate_rows"]].sum())


def trade_id_gaps(con, data_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Binance aggregate-trade ids are consecutive per symbol; holes are trades we missed.
    Read hour by hour; a hole across the top of an hour is found from the last id seen."""
    state, holes = {}, []
    hg = hour_globs(data_dir, "trades")
    for i, (label, g) in enumerate(hg):
        if i % 12 == 0:
            progress(f"  trade ids: hour {i + 1}/{len(hg)} ({label}:00 UTC)")
        df = con.sql(f"""SELECT venue, symbol, agg_id, min(ts_local) AS ts FROM {read_hour(g)}
                         GROUP BY ALL ORDER BY venue, symbol, agg_id""").df()
        for (v, sym), grp in df.groupby(["venue", "symbol"], sort=False):
            ids, ts = grp.agg_id.to_numpy(np.int64), grp.ts.to_numpy(np.int64)
            st = state.get((v, sym))
            if st is not None:
                keep = ids > st["last_id"]                  # a copy already seen last hour
                ids, ts = ids[keep], ts[keep]
                if not len(ids):
                    continue
                pid, pts, cid, cts = np.r_[st["last_id"], ids[:-1]], np.r_[st["last_ts"], ts[:-1]], ids, ts
            else:
                st = {"first": int(ids[0]), "received": 0}
                pid, pts, cid, cts = ids[:-1], ts[:-1], ids[1:], ts[1:]
            m = cid - pid > 1
            if m.any():
                holes.append(pd.DataFrame({"venue": v, "symbol": sym, "prev_ts": pts[m], "ts": cts[m],
                                           "missing_ids": cid[m] - pid[m] - 1}))
            st.update(received=st["received"] + len(ids), last_id=int(ids[-1]), last_ts=int(ts[-1]))
            state[(v, sym)] = st
    summary = pd.DataFrame([{"venue": v, "symbol": sym, "received": st["received"],
                             "expected": st["last_id"] - st["first"] + 1} for (v, sym), st in sorted(state.items())])
    if summary.empty:
        return summary, pd.DataFrame()
    summary["missing"] = summary.expected - summary.received
    summary["received_pct"] = 100 * summary.received / summary.expected
    h = (pd.concat(holes, ignore_index=True).sort_values("missing_ids", ascending=False).head(15)
         if holes else pd.DataFrame(columns=["venue", "symbol", "prev_ts", "ts", "missing_ids"]))
    h["after_utc"] = h.prev_ts.map(utc)
    h["resumed_utc"] = h.ts.map(utc)
    return summary, h[["venue", "symbol", "after_utc", "resumed_utc", "missing_ids"]]


# ------------------------------------------------------------------ 5. book sanity

def quote_sanity(con) -> pd.DataFrame:
    return con.sql("""
        SELECT venue, symbol, count(*) AS rows,
               count(*) FILTER (WHERE bid_px > ask_px) AS crossed,
               count(*) FILTER (WHERE bid_px = ask_px) AS locked,
               count(*) FILTER (WHERE bid_px <= 0 OR ask_px <= 0 OR bid_qty <= 0 OR ask_qty <= 0) AS non_positive,
               approx_quantile(ask_px - bid_px, 0.5) AS median_spread_usd,
               avg((ask_px - bid_px) / ((ask_px + bid_px) / 2) * 1e4) AS mean_spread_bp
        FROM bbo GROUP BY ALL ORDER BY ALL""").df()


def book_checks(con, tables, ev: pd.DataFrame, data_dir: Path) -> dict[str, pd.DataFrame]:
    out = {}
    if "book" not in tables:
        return out
    # Time valid: from each valid row to the next row (valid or not) on the same venue, capped at
    # 5 s. Hour by hour; the step across the top of each hour is added from the last row seen.
    per_hour = []
    hg = hour_globs(data_dir, "book")
    for i, (label, g) in enumerate(hg):
        if i % 12 == 0:
            progress(f"  book validity: hour {i + 1}/{len(hg)} ({label}:00 UTC)")
        per_hour.append(con.sql(f"""
            WITH o AS (SELECT venue, ts_local, book_valid,
                              lead(ts_local) OVER (PARTITION BY venue ORDER BY ts_local, recv_seq) AS nxt
                       FROM {read_hour(g)})
            SELECT venue, count(*) FILTER (WHERE NOT book_valid) AS invalid_marks,
                   sum(CASE WHEN book_valid AND nxt IS NOT NULL THEN least(nxt - ts_local, 5 * {US}) ELSE 0 END) AS valid_us,
                   min(ts_local) AS first_ts, max(ts_local) AS last_ts, arg_max(book_valid, ts_local) AS last_valid
            FROM o GROUP BY venue""").df())
    rows = []
    if per_hour:
        for v, gv in pd.concat(per_hour, ignore_index=True).sort_values("first_ts").groupby("venue"):
            prev_valid = gv.last_valid.to_numpy()[:-1].astype(bool)
            step = np.minimum(gv.first_ts.to_numpy()[1:] - gv.last_ts.to_numpy()[:-1], 5 * US)
            valid = gv.valid_us.sum() + step[prev_valid].sum()
            rows.append({"venue": v, "invalid_marks": int(gv.invalid_marks.sum()), "valid_hours": valid / US / 3600,
                         "span_hours": (gv.last_ts.max() - gv.first_ts.min()) / US / 3600})
    out["validity"] = pd.DataFrame(rows)
    if len(out["validity"]):
        out["validity"]["valid_pct"] = 100 * out["validity"].valid_hours / out["validity"].span_hours

    b = ev[ev.event.isin(["book_refresh_check", "book_invalid", "book_snapshot_failed"])] if len(ev) else ev
    if len(b):
        rows = []
        for stream_conn, g in b.groupby(b.conn_id.str.split("-").str[0]):
            checks = g[g.event == "book_refresh_check"]
            rows.append({"book": stream_conn, "refresh_checks": len(checks),
                         "matched": int(checks.top_levels_match.sum()) if len(checks) else 0,
                         "invalidations": int((g.event == "book_invalid").sum()),
                         "snapshot_failures": int((g.event == "book_snapshot_failed").sum())})
        out["self_checks"] = pd.DataFrame(rows)
        inv = b[b.event == "book_invalid"]
        out["invalid_reasons"] = inv[["ts_utc", "conn_id", "reason"]] if len(inv) else pd.DataFrame()

    if "depth" in tables:
        # Where our book and Binance's depth10 snapshot carry the same update id, they
        # describe the same instant: compare the top 10 levels exactly.
        # Hour by hour: the two rows for one update id arrive within milliseconds.
        book_hours = dict(hour_globs(data_dir, "book"))
        parts = []
        hg = hour_globs(data_dir, "depth")
        for i, (label, g) in enumerate(hg):
            if i % 12 == 0:
                progress(f"  book vs depth10: hour {i + 1}/{len(hg)} ({label}:00 UTC)")
            if label not in book_hours:
                continue
            parts.append(con.sql(f"""
                WITH b AS (SELECT venue, update_id, bid_px[1:10] AS bp, bid_qty[1:10] AS bq,
                                  ask_px[1:10] AS ap, ask_qty[1:10] AS aq FROM {read_hour(book_hours[label])} WHERE book_valid),
                     d AS (SELECT venue, update_id, bid_px AS bp, bid_qty AS bq, ask_px AS ap, ask_qty AS aq
                           FROM {read_hour(g)} WHERE symbol = 'BTCUSDT')
                SELECT d.venue, count(*) AS depth10_snapshots,
                       count(b.update_id) AS same_update_id,
                       count(*) FILTER (WHERE b.bp = d.bp AND b.bq = d.bq AND b.ap = d.ap AND b.aq = d.aq) AS identical_top10
                FROM d LEFT JOIN b ON d.venue = b.venue AND d.update_id = b.update_id
                GROUP BY d.venue""").df())
        if parts:
            out["vs_depth10"] = pd.concat(parts, ignore_index=True).groupby("venue", as_index=False).sum()
    return out


# ------------------------------------------------------------------ 6. clock

def clock_offset(con, minutes: int = 10) -> pd.DataFrame:
    """Lower envelope of (ts_local - ts_exchange) per window on Binance perp quotes.

    Each message's (ts_local - ts_exchange) = network delay + (our clock - exchange clock).
    The smallest value in a window is the fastest message, so it tracks the clock offset
    plus a near-constant minimum network delay. Changes in it over time are our clock
    drifting (or being corrected); a negative value means our clock is behind.
    """
    w = minutes * 60 * US
    df = con.sql(f"""
        SELECT ts_local // {w} * {w} AS t, min(ts_local - ts_exchange) / 1000.0 AS min_ms,
               approx_quantile(ts_local - ts_exchange, 0.5) / 1000.0 AS median_ms
        FROM bbo WHERE venue = 'binance_um' AND symbol = 'BTCUSDT' AND ts_exchange IS NOT NULL
        GROUP BY 1 ORDER BY 1""").df()
    df["utc"] = df.t.map(utc)
    df["step_ms"] = df.min_ms.diff()
    return df[["utc", "min_ms", "median_ms", "step_ms"]]


def clock_summary(off: pd.DataFrame, minutes: int = 10) -> dict:
    if len(off) < 3:
        return {}
    steps = off[off.step_ms.abs() > 100]          # jumps much larger than normal drift
    smooth = off[off.step_ms.abs() <= 100]
    drift = smooth.step_ms.median() * (60 / minutes)
    return {"drift_ms_per_hour": drift, "first_offset_ms": off.min_ms.iloc[0],
            "last_offset_ms": off.min_ms.iloc[-1], "steps": steps}


# ------------------------------------------------------------------ 7. cross-venue

def cross_venue(con, tables) -> pd.DataFrame:
    """Per-second last mid on each venue, then differences in bp against Binance spot."""
    if "bbo" not in tables:
        return pd.DataFrame()
    df = con.sql(f"""
        WITH m AS (SELECT venue, ts_local // {US} AS s, arg_max((bid_px + ask_px) / 2, ts_local) AS mid
                   FROM bbo WHERE symbol = 'BTCUSDT' GROUP BY ALL)
        SELECT s, venue, mid FROM m""").df()
    wide = df.pivot(index="s", columns="venue", values="mid")
    if "binance_spot" not in wide:
        return pd.DataFrame()
    rows = []
    for v in wide.columns:
        if v == "binance_spot":
            continue
        diff = (1e4 * np.log(wide[v] / wide["binance_spot"])).dropna()
        if len(diff):
            rows.append({"venue_vs_binance_spot": v, "seconds": len(diff), "mean_bp": diff.mean(),
                         "std_bp": diff.std(), "p1_bp": diff.quantile(0.01), "p99_bp": diff.quantile(0.99)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ 8. liquidations & funding

def liquidations_funding(con, tables) -> dict[str, pd.DataFrame]:
    out = {}
    if "liquidations" in tables:
        out["liquidations"] = con.sql("""
            SELECT symbol, side, count(*) AS events, sum(filled_qty * avg_price) AS notional_usd,
                   max(filled_qty * avg_price) AS largest_usd
            FROM liquidations GROUP BY ALL ORDER BY ALL""").df()
    if "mark" in tables:
        out["funding"] = con.sql("""
            SELECT symbol, count(*) AS rows, min(funding_rate) * 1e4 AS min_funding_bp,
                   max(funding_rate) * 1e4 AS max_funding_bp, count(DISTINCT next_funding_time) AS funding_times
            FROM mark GROUP BY ALL ORDER BY ALL""").df()
    return out


# ------------------------------------------------------------------ report

def build_report(data_dir: Path, logs_dir: Path) -> str:
    con, tables = connect(data_dir)
    ev = read_events(logs_dir)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out = [f"# Data-quality report\n\n_Generated {now} by `python -m research.quality` "
           f"from `{data_dir.as_posix()}` and `{logs_dir.as_posix()}`._\n"]

    progress("1/8 coverage")
    out.append("\n## 1. Coverage\n\n" + md_table(coverage(con, tables)))

    progress("2/8 collector sessions")
    s = sessions(ev, logs_dir)
    out.append("\n## 2. Collector sessions\n\nProcess starts and stops, unexpected disconnects "
               "(with the reason the collector logged), planned 23 h rotations and failed "
               "subscriptions.\n\n" + md_table(s["lifecycle"]))
    out.append("\nProcess restarts by the Windows wrapper (`logs/restarts.log`): "
               + (f"{len(s['restarts'])}\n\n```\n" + "\n".join(s["restarts"][-20:]) + "\n```\n"
                  if s["restarts"] else "none.\n"))

    progress("3/8 gaps")
    g_sum, g_detail = gaps(con, tables)
    out.append("\n## 3. Gaps\n\nStreams that should never fall silent. A gap is a silence longer than "
               "the stream's normal maximum (`normal_silence_s`); `silent_s_total` counts every second "
               "with no message at all, including normal ones.\n\n" + md_table(g_sum))
    for label, g in g_detail.items():
        if len(g):
            out.append(f"\nLongest gaps, {label}:\n\n" + md_table(g))

    progress("4/8 duplicates and missing trades (hour by hour)")
    out.append("\n## 4. Duplicates and missing trades\n\nDuplicates are expected where two connections "
               "overlap (planned rotation) and in Bybit's level-1 book, which re-sends an unchanged "
               "snapshot (same update id) after 3 s. Both are dropped by id downstream.\n\n"
               + md_table(duplicates(con, tables, data_dir)))
    if "trades" in tables:
        t_sum, holes = trade_id_gaps(con, data_dir)
        out.append("\nBinance aggregate-trade ids are consecutive, so `missing` is the exact number "
                   "of aggregate trades we never received.\n\n" + md_table(t_sum)
                   + "\nLargest holes:\n\n" + md_table(holes))

    progress("5/8 book sanity (hour by hour)")
    out.append("\n## 5. Book sanity\n\nTop-of-book quotes: crossed (bid > ask), locked (bid = ask), "
               "non-positive prices or sizes.\n\n" + md_table(quote_sanity(con)))
    bc = book_checks(con, tables, ev, data_dir)
    if "validity" in bc:
        out.append("\nLocal order book: share of time the book was valid.\n\n" + md_table(bc["validity"]))
    if "self_checks" in bc:
        out.append("\nEvery 30 min the running book is compared with one rebuilt from a fresh snapshot:\n\n"
                   + md_table(bc["self_checks"]))
    if "invalid_reasons" in bc and len(bc["invalid_reasons"]):
        out.append("\nWhy the book went invalid:\n\n" + md_table(bc["invalid_reasons"]))
    if "vs_depth10" in bc:
        out.append("\nOur book against Binance's own `depth10` snapshots, wherever both carry the same "
                   "update id (the same instant). On spot every snapshot lines up with a diff event; on the "
                   "perp the two streams are cut at different update ids, so only some instants coincide. "
                   "Where they do, the top 10 levels should be identical.\n\n" + md_table(bc["vs_depth10"]))

    progress("6/8 clock")
    off = clock_offset(con)
    cs = clock_summary(off)
    out.append("\n## 6. Clock\n\n`min_ms` is the smallest `ts_local - ts_exchange` in each 10-minute "
               "window on Binance perp quotes: our clock offset plus the minimum network delay. "
               "Negative means our clock is behind the exchange.\n")
    if cs:
        out.append(f"\n- Drift: **{cs['drift_ms_per_hour']:+.1f} ms per hour**\n"
                   f"- Offset at start {cs['first_offset_ms']:+.0f} ms, at end {cs['last_offset_ms']:+.0f} ms\n"
                   f"- Sudden jumps (> 100 ms between windows, e.g. Windows correcting the clock): "
                   f"{len(cs['steps'])}\n")
        if len(cs["steps"]):
            out.append("\n" + md_table(cs["steps"]))
    hourly = off.iloc[::6] if len(off) > 24 else off
    out.append("\n" + md_table(hourly))

    progress("7/8 cross-venue")
    out.append("\n## 7. Cross-venue\n\nPer-second mid-price difference against Binance spot (bp).\n\n"
               + md_table(cross_venue(con, tables)))

    progress("8/8 liquidations and funding")
    lf = liquidations_funding(con, tables)
    if lf:
        out.append("\n## 8. Liquidations and funding\n\nLiquidations are a **sample**: Binance pushes at "
                   "most one per symbol per second (the largest).\n\n")
        for k, v in lf.items():
            out.append(f"\n{k.capitalize()}:\n\n" + md_table(v))
    return "".join(out)


def main() -> None:
    p = argparse.ArgumentParser(description="Data-quality report over the captured data.")
    p.add_argument("--data", default="data")
    p.add_argument("--logs", default="logs")
    p.add_argument("--out", default="reports/data_quality.md")
    args = p.parse_args()
    progress("data-quality report started; progress lines below, the report itself prints at the end")
    report = build_report(Path(args.data), Path(args.logs))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(report)
    print(f"\nWritten to {out}")


if __name__ == "__main__":
    main()
