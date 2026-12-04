"""Comparison models (e) and (f) from DECISIONS.md, entry 5: queue imbalance alone.

    python -m research.reference          # writes reports/results/ref_e_y<h>.json, ref_f_y<h>.json

(e) line:  move = a + b q
(f) curve: move = a + b q + c q^2 + d q^3      (q = queue imbalance)
Ordinary least squares on each fold's training rows, no tuning; same folds, rows and scores
as every other model. Development rows only.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .metrics import score
from .split import HORIZONS, load_dev, usable_rows, walk_forward

POWERS = {"e": 1, "f": 3}


def design(q: np.ndarray, power: int) -> np.ndarray:
    return np.column_stack([q ** k for k in range(power + 1)])


def evaluate(df, key: str, horizon: int) -> dict:
    d = usable_rows(df, horizon)
    q = d["queue_imb"].to_numpy(np.float64)
    y = d[f"y{horizon}"].to_numpy(np.float64)
    t = d["t"].to_numpy()
    folds, info = [], []
    for k, (tr, te) in enumerate(walk_forward(t, horizon), 1):
        beta, *_ = np.linalg.lstsq(design(q[tr], POWERS[key]), y[tr], rcond=None)
        folds.append(score(y[te], design(q[te], POWERS[key]) @ beta))
        info.append({"fold": k, "train_rows": int(len(tr)), "test_rows": int(len(te)), "coef": beta.tolist()})
    grid = [{"params": {"power": POWERS[key]}, "folds": folds,
             "mean_r2_zero": float(np.mean([f["r2_zero"] for f in folds]))}]
    return {"model": f"ref_{key}", "horizon": horizon, "features": ["queue_imb"],
            "folds": info, "grid": grid, "chosen": 0}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default="data/features")
    ap.add_argument("--out", default="reports/results")
    args = ap.parse_args(argv)
    df = load_dev(args.features)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for h in HORIZONS:
        for key in POWERS:
            res = evaluate(df, key, h)
            (out / f"ref_{key}_y{h}.json").write_text(json.dumps(res, indent=1))
            r2 = [f["r2_zero"] * 100 for f in res["grid"][0]["folds"]]
            print(f"{h:>2} s  ({key}) {'line ' if key == 'e' else 'curve'}  R2_zero % per fold: "
                  + " ".join(f"{v:6.2f}" for v in r2) + f"  mean {np.mean(r2):6.2f}")
    print(f"written to {out}/")


if __name__ == "__main__":
    main()
