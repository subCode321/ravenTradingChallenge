"""Feature build: order-flow arithmetic, no peeking at the future, duplicates, holdout fence."""

from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from research import features as F
from research import split as S
from research.data import connect
from research.metrics import dir_acc, r2_zero

US = 1_000_000
T0 = 1_796_266_800          # 3 Dec 2026 03:00:00 UTC


def _write(root: Path, table: str, rows: list[dict]) -> None:
    d = root / table
    d.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), d / f"part-{len(list(d.iterdir()))}.parquet")


def _market(root: Path, seconds: int = 900, seed: int = 0, dup: bool = False) -> None:
    """A random-walk market: ~5 spot quotes, 2 perp, 1 Bybit, 1 depth, 1 trade per second."""
    rng = np.random.default_rng(seed)
    px = 60_000.0
    bbo, depth, trades = [], [], []
    uid = 1
    for s in range(seconds):
        for k in range(5):
            px += rng.choice([-0.01, 0, 0.01])
            ts = (T0 + s) * US + k * 150_000 + 1
            row = dict(ts_local=ts, venue="binance_spot", symbol="BTCUSDT", update_id=uid,
                       bid_px=px, bid_qty=float(rng.uniform(0.1, 5)), ask_px=px + 0.01,
                       ask_qty=float(rng.uniform(0.1, 5)))
            bbo.append(row)
            if dup and k == 2:
                bbo.append({**row, "ts_local": ts + 50})      # same event from a second connection
            uid += 1
        for k in range(2):
            bbo.append(dict(ts_local=(T0 + s) * US + 300_000 + k * 400_000, venue="binance_um",
                            symbol="BTCUSDT", update_id=uid, bid_px=px + 5, bid_qty=1.0,
                            ask_px=px + 5.1, ask_qty=1.0))
            uid += 1
        bbo.append(dict(ts_local=(T0 + s) * US + 500_000, venue="bybit_linear", symbol="BTCUSDT",
                        update_id=uid, bid_px=px + 4, bid_qty=1.0, ask_px=px + 4.1, ask_qty=1.0))
        uid += 1
        depth.append(dict(ts_local=(T0 + s) * US + 600_000, venue="binance_spot", symbol="BTCUSDT",
                          update_id=uid, bid_qty=list(rng.uniform(0, 3, 10)),
                          ask_qty=list(rng.uniform(0, 3, 10))))
        uid += 1
        trades.append(dict(ts_local=(T0 + s) * US + 700_000, venue="binance_spot", symbol="BTCUSDT",
                           agg_id=s, price=px, qty=float(rng.uniform(0.01, 1)),
                           is_buyer_maker=bool(rng.integers(2))))
    _write(root, "bbo", bbo)
    _write(root, "depth", depth)
    _write(root, "trades", trades)


def test_order_flow_imbalance_by_hand(tmp_path):
    # Cont-Kukanov-Stoikov: bid up -> +new bid size; bid same -> change in bid size; etc.
    q = [  # (bid_px, bid_qty, ask_px, ask_qty)
        (100.0, 5, 100.1, 5),
        (100.0, 7, 100.1, 5),   # bid size +2              -> +2
        (100.1, 3, 100.2, 4),   # bid up (+3), ask up (+5) -> +8
        (100.1, 3, 100.1, 1),   # ask down: -1 (new ask)   -> -1
    ]
    rows = [dict(ts_local=(T0 + 1) * US + i, venue="binance_spot", symbol="BTCUSDT", update_id=i + 1,
                 bid_px=b, bid_qty=float(bq), ask_px=a, ask_qty=float(aq))
            for i, (b, bq, a, aq) in enumerate(q)]
    _write(tmp_path, "bbo", rows)
    _write(tmp_path, "depth", [dict(ts_local=0, venue="x", symbol="x", update_id=0, bid_qty=[1.0], ask_qty=[1.0])])
    _write(tmp_path, "trades", [dict(ts_local=0, venue="x", symbol="x", agg_id=0, price=1.0, qty=1.0, is_buyer_maker=True)])
    con, _ = connect(tmp_path)
    s = F._per_second(con, T0 * US, (T0 + 3) * US)["spot"].set_index("t")
    assert s.loc[T0 + 2, "ofi"] == pytest.approx(2 + 8 - 1)
    assert s.loc[T0 + 2, "mid"] == pytest.approx(100.1)          # last quote of the second


def test_features_do_not_peek(tmp_path):
    """Features at t must be identical whether or not any data after t exists."""
    _market(tmp_path)
    con, _ = connect(tmp_path)
    full = F.build_grid(F.per_second(con, T0, T0 + 900))
    cut = T0 + 700
    part = F.build_grid(F.per_second(con, T0, cut))
    cols = F.BASE + F.HANDMADE
    a, b = full.loc[:cut, cols], part.loc[:cut, cols]
    assert a.notna().any().all()
    pd.testing.assert_frame_equal(a, b)


def test_spot_one_second_return(tmp_path):
    _market(tmp_path)
    g = F.build_grid(F.per_second(connect(tmp_path)[0], T0, T0 + 400))
    five = g.spot_move_1.rolling(5).sum().dropna()          # five 1 s returns add up to the 5 s move
    assert len(five) > 300 and np.allclose(five, g.spot_move_5.loc[five.index], atol=1e-9)


def test_duplicates_from_overlapping_connections_change_nothing(tmp_path):
    _market(tmp_path / "clean", seed=1)
    _market(tmp_path / "dup", seed=1, dup=True)
    g = [F.build_grid(F.per_second(connect(tmp_path / k)[0], T0, T0 + 600)) for k in ("clean", "dup")]
    pd.testing.assert_frame_equal(g[0], g[1])


def test_gap_blocks_rows_for_300_seconds():
    idx = pd.RangeIndex(T0, T0 + 1000, name="t")
    sec = pd.DataFrame({"mid": 60_000.0, "bq": 1.0, "aq": 2.0, "perp_mid": 60_005.0, "bybit_mid": 60_004.0,
                        "bid10": 5.0, "ask10": 5.0, "ofi": 0.0, "signed_vol": 0.0, "vol": 0.0}, index=idx)
    sec.loc[T0 + 400:T0 + 409, ["mid", "bq", "aq"]] = np.nan      # 10 s without spot quotes
    g = F.build_grid(sec)
    bad = g.index[~g.history_ok]
    assert (T0 + 405) in bad and (T0 + 705) in bad and (T0 + 715) not in bad
    assert np.isnan(g.loc[T0 + 395, "y30"]) and not np.isnan(g.loc[T0 + 360, "y30"])


def test_split_keeps_holdout_out_of_development(tmp_path):
    h0 = S.HOLDOUT_START_S
    idx = pd.RangeIndex(h0 - 100, h0 + 100, name="t")
    g = pd.DataFrame({c: 0.1 for c in F.BASE + F.HANDMADE + ["spot_move_1"] + F.TARGETS}, index=idx)
    g["history_ok"] = True
    dev, hold = F.split_and_write(g, tmp_path)
    assert dev.index.max() < h0 <= hold.index.min()
    for h in S.HORIZONS:
        labelled = dev.index[dev[f"y{h}"].notna()]
        assert (labelled + h <= h0).all() and (h0 - h) in labelled


def test_holdout_is_locked_until_freeze(tmp_path):
    dec = tmp_path / "DECISIONS.md"
    dec.write_text("# Decisions\n\n## 1. Hypothesis\nI do not freeze anything yet.\n", encoding="utf-8")
    with pytest.raises(PermissionError):
        S.load_holdout(tmp_path, dec)
    dec.write_text(dec.read_text() + "\n## 7. Freeze: final models\n", encoding="utf-8")
    assert S.holdout_unlocked(dec)
    assert not S.holdout_unlocked(Path(__file__).parents[1] / "DECISIONS.md")


def test_walk_forward_purges_overlapping_labels():
    t = np.arange(10_000)
    for h in (5, 30):
        folds = S.walk_forward(t, h)
        assert len(folds) == 5
        for tr, te in folds:
            assert t[tr].max() + h < t[te].min()
            assert len(np.intersect1d(tr, te)) == 0


def test_metrics():
    y = np.array([2.0, -2.0, 0.5, -3.0])
    assert r2_zero(y, np.zeros(4)) == 0.0
    assert r2_zero(y, y) == 1.0
    assert dir_acc(y, np.array([1.0, 1.0, -9.0, -1.0]), theta=1.0) == pytest.approx(2 / 3)


def test_fine_windows_do_not_peek_and_match_the_per_second_quote(tmp_path):
    from research import features_fine as FF
    _market(tmp_path)
    con, _ = connect(tmp_path)
    secs = np.arange(T0 + 100, T0 + 400)
    full = FF.build(con, secs)
    cut = FF.build(con, secs[:150])                      # queries stop at the last requested second
    cols = FF.fine_columns()
    pd.testing.assert_frame_equal(full.iloc[:150][cols].reset_index(drop=True),
                                  cut[cols].reset_index(drop=True))
    g = F.build_grid(F.per_second(con, T0, T0 + 400))
    assert np.allclose(full["b19_qi"].to_numpy(), g.loc[secs, "queue_imb"].to_numpy(), atol=1e-6)
