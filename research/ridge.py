"""Ridge baselines (a) and (b) from DECISIONS.md, on the 5 purged walk-forward folds.

    python -m research.ridge                       # reads data/features/features_dev.parquet
    python -m research.ridge --features DIR

(a) ridge on the base feature set; (b) ridge on base + the two hand-made non-linear terms.
For each horizon (5 s, 30 s) and each of the 20 penalty values in ALPHAS, the model is fitted
on each fold's training rows and scored on its test rows. The penalty with the best mean R^2
against zero across the folds is chosen; the same 20-setting budget is given to the network.
Features are standardised with the training rows' mean and std only.

Development rows only: this module never reads the holdout.
Writes reports/results/ridge_<a|b>_y<h>.json and prints a summary.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .features import BASE, HANDMADE
from .metrics import score
from .split import HORIZONS, load_dev, walk_forward

ALPHAS = np.logspace(-2, 7, 20)
FEATURE_SETS = {"a": BASE, "b": BASE + HANDMADE}


def fit_path(X: np.ndarray, y: np.ndarray, alphas=ALPHAS):
    """Standardise on X, then closed-form ridge for every alpha. Returns (mu, sd, b0, [beta])."""
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1.0
    Z = (X - mu) / sd
    b0 = y.mean()
    G, c = Z.T @ Z, Z.T @ (y - b0)
    eye = np.eye(Z.shape[1])
    return mu, sd, b0, [np.linalg.solve(G + a * eye, c) for a in alphas]


def evaluate(df: pd.DataFrame, features: list[str], horizon: int) -> dict:
    d = df.dropna(subset=[f"y{horizon}"]).sort_values("t")
    X = d[features].to_numpy(np.float64)
    y = d[f"y{horizon}"].to_numpy(np.float64)
    t = d["t"].to_numpy()
    folds = walk_forward(t, horizon)

    per_alpha = [[] for _ in ALPHAS]
    fold_info = []
    for k, (tr, te) in enumerate(folds, 1):
        mu, sd, b0, betas = fit_path(X[tr], y[tr])
        Zte = (X[te] - mu) / sd
        for i, beta in enumerate(betas):
            per_alpha[i].append(score(y[te], b0 + Zte @ beta))
        fold_info.append({"fold": k, "train_rows": int(len(tr)), "test_rows": int(len(te)),
                          "test_from_utc": str(pd.Timestamp(t[te[0]], unit="s")),
                          "test_to_utc": str(pd.Timestamp(t[te[-1]], unit="s"))})

    grid = [{"params": {"alpha": float(a)}, "folds": s,
             "mean_r2_zero": float(np.mean([f["r2_zero"] for f in s]))}
            for a, s in zip(ALPHAS, per_alpha)]
    best = max(range(len(grid)), key=lambda i: grid[i]["mean_r2_zero"])
    return {"horizon": horizon, "features": features, "folds": fold_info,
            "grid": grid, "chosen": best}


def summary_line(name: str, res: dict) -> str:
    ch = res["grid"][res["chosen"]]
    r2 = [f["r2_zero"] * 100 for f in ch["folds"]]
    ic = [f["ic"] for f in ch["folds"]]
    da = [f["dir_acc_1bp"] for f in ch["folds"]]
    params = " ".join(f"{k}={v:.3g}" if isinstance(v, float) else f"{k}={v}"
                      for k, v in ch["params"].items())
    return (f"{name:<10} {params}\n{'':<10} "
            f"R2_zero % per fold: {' '.join(f'{v:6.2f}' for v in r2)}  mean {np.mean(r2):6.2f} | "
            f"IC mean {np.mean(ic):.3f} | dir acc (>1bp) mean {np.mean(da):.3f}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default="data/features")
    ap.add_argument("--out", default="reports/results")
    args = ap.parse_args(argv)
    df = load_dev(args.features)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for h in HORIZONS:
        print(f"\n--- {h} s horizon ---")
        for key, feats in FEATURE_SETS.items():
            res = evaluate(df, feats, h)
            res["model"] = f"ridge_{key}"
            (out / f"ridge_{key}_y{h}.json").write_text(json.dumps(res, indent=1))
            print(summary_line(f"ridge ({key})", res))
        for f in res["folds"]:
            print(f"  fold {f['fold']}: train {f['train_rows']:>7,} rows, "
                  f"test {f['test_rows']:>6,} rows, {f['test_from_utc']} .. {f['test_to_utc']}")
    print(f"\nwritten to {out}/")


if __name__ == "__main__":
    main()
