"""Calm/busy regime tests (DECISIONS.md, entry 6).

    python -m research.regime            # (f) per bucket and ridge (b) + regime, both horizons
    python -m research.deep --family mlp_tanh_regime   # the network version

Regime measure, past data only: rv_15m / rv_60m = sqrt(mean of vol_30^2 over the rows in the
last 15 / 60 minutes), bp per 30 s. Buckets = terciles of rv_15m, cut-offs from each fold's
training rows only.

For holdout scoring, add_regime_columns must be run on development + holdout rows together,
so the first hour of the holdout has its history (the measure only looks backwards).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .features import BASE, HANDMADE
from .metrics import score
from .ridge import ALPHAS, fit_path
from .split import HORIZONS, load_dev, usable_rows, walk_forward

WINDOWS = {"rv_15m": 900, "rv_60m": 3600}
REGIME_INPUTS = ["log_rv_15m", "log_rv_60m"]        # what the network gets


def add_regime_columns(df: pd.DataFrame) -> pd.DataFrame:
    d = df.sort_values("t").reset_index(drop=True)
    v2 = pd.Series(d["vol_30"].to_numpy(np.float64) ** 2, index=pd.to_datetime(d["t"], unit="s"))
    for name, w in WINDOWS.items():
        rv = np.sqrt(v2.rolling(f"{w}s").mean().to_numpy())      # window (t - w, t]: past only
        d[name] = rv
        d[f"log_{name}"] = np.log(rv + 0.1)
    return d


def buckets(rv: np.ndarray, cuts: np.ndarray) -> np.ndarray:
    return np.searchsorted(cuts, rv, side="right")              # 0 calm, 1 normal, 2 busy


def _cubic(q):
    return np.column_stack([np.ones_like(q), q, q ** 2, q ** 3])


def f_per_bucket(d: pd.DataFrame, h: int) -> dict:
    q = d["queue_imb"].to_numpy(float); y = d[f"y{h}"].to_numpy(float)
    rv = d["rv_15m"].to_numpy(float); t = d["t"].to_numpy()
    folds, base_folds, per_bucket = [], [], []
    for tr, te in walk_forward(t, h):
        cuts = np.quantile(rv[tr], [1 / 3, 2 / 3])
        btr, bte = buckets(rv[tr], cuts), buckets(rv[te], cuts)
        pred = np.zeros(len(te))
        for b in range(3):
            beta, *_ = np.linalg.lstsq(_cubic(q[tr][btr == b]), y[tr][btr == b], rcond=None)
            pred[bte == b] = _cubic(q[te][bte == b]) @ beta
        beta0, *_ = np.linalg.lstsq(_cubic(q[tr]), y[tr], rcond=None)
        base = _cubic(q[te]) @ beta0
        folds.append(score(y[te], pred)); base_folds.append(score(y[te], base))
        per_bucket.append({name: {"share": float(np.mean(bte == b)),
                                  "r2_bucketed": score(y[te][bte == b], pred[bte == b])["r2_zero"],
                                  "r2_single": score(y[te][bte == b], base[bte == b])["r2_zero"]}
                           for b, name in enumerate(("calm", "normal", "busy"))})
    return {"model": "ref_f_regime", "horizon": h, "grid": [{"params": {"buckets": 3}, "folds": folds,
            "mean_r2_zero": float(np.mean([f["r2_zero"] for f in folds]))}], "chosen": 0,
            "twin_folds": base_folds, "per_bucket": per_bucket}


def ridge_regime(d: pd.DataFrame, h: int) -> dict:
    X0 = d[BASE + HANDMADE].to_numpy(float); y = d[f"y{h}"].to_numpy(float)
    q = d["queue_imb"].to_numpy(float); rv = d["rv_15m"].to_numpy(float); t = d["t"].to_numpy()
    per_alpha = [[] for _ in ALPHAS]
    for tr, te in walk_forward(t, h):
        cuts = np.quantile(rv[tr], [1 / 3, 2 / 3])

        def extra(rows):
            b = buckets(rv[rows], cuts)
            dn, db = (b == 1).astype(float), (b == 2).astype(float)
            return np.column_stack([dn, db, q[rows] * dn, q[rows] * db, q[rows] ** 3 * dn, q[rows] ** 3 * db])
        Xtr, Xte = np.hstack([X0[tr], extra(tr)]), np.hstack([X0[te], extra(te)])
        mu, sd, b0, betas = fit_path(Xtr, y[tr])
        for i, beta in enumerate(betas):
            per_alpha[i].append(score(y[te], b0 + ((Xte - mu) / sd) @ beta))
    grid = [{"params": {"alpha": float(a)}, "folds": s, "mean_r2_zero": float(np.mean([f["r2_zero"] for f in s]))}
            for a, s in zip(ALPHAS, per_alpha)]
    return {"model": "ridge_b_regime", "horizon": h, "grid": grid,
            "chosen": max(range(len(grid)), key=lambda i: grid[i]["mean_r2_zero"])}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default="data/features")
    ap.add_argument("--out", default="reports/results")
    args = ap.parse_args(argv)
    df = add_regime_columns(load_dev(args.features))
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    for h in HORIZONS:
        d = usable_rows(df, h)
        for res in (f_per_bucket(d, h), ridge_regime(d, h)):
            (out / f"{res['model']}_y{h}.json").write_text(json.dumps(res, indent=1))
            r2 = [f["r2_zero"] * 100 for f in res["grid"][res["chosen"]]["folds"]]
            print(f"{h:>2} s {res['model']:<16} " + " ".join(f"{v:6.2f}" for v in r2) + f"  mean {np.mean(r2):6.2f}")
    print(f"written to {out}/")


if __name__ == "__main__":
    main()
