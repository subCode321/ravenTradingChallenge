"""DECISIONS.md, entry 8: volatility-scaled (f) and ridge (b), and the fixed three-model average.

    python -m research.combine --results reports/results      # needs ref/ridge/deep results there
    python -m research.deep --family mlp_tanh_vs               # the network versions
    python -m research.deep --family transformer_vs

A. Volatility scaling: train on z = y / s with s = max(rv_15m, 0.5 bp), predict y = z_hat * s.
B. Average: equal weights on (f), the tanh network and the Transformer, each re-fitted with the
   setting already chosen in its search (same seeds, so each member reproduces its score).
Development rows only. Scores are always on the raw move y.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from . import deep
from .features import BASE, HANDMADE
from .metrics import score
from .regime import add_regime_columns
from .ridge import ALPHAS, fit_path
from .split import HORIZONS, load_dev, usable_rows, walk_forward

MEMBERS = ("ref_f", "deep_mlp_tanh", "deep_transformer")


def _cubic(q):
    return np.column_stack([np.ones_like(q), q, q ** 2, q ** 3])


def _result(model, h, grid):
    return {"model": model, "horizon": h, "grid": grid,
            "chosen": max(range(len(grid)), key=lambda i: grid[i]["mean_r2_zero"])}


def f_vs(d, h) -> dict:
    q, y, t = d["queue_imb"].to_numpy(float), d[f"y{h}"].to_numpy(float), d["t"].to_numpy()
    s = deep.vol_scale(d)
    folds = []
    for tr, te in walk_forward(t, h):
        beta, *_ = np.linalg.lstsq(_cubic(q[tr]), y[tr] / s[tr], rcond=None)
        folds.append(score(y[te], (_cubic(q[te]) @ beta) * s[te]))
    return _result("ref_f_vs", h, [{"params": {"power": 3, "vol_scaled": True}, "folds": folds,
                                    "mean_r2_zero": float(np.mean([f["r2_zero"] for f in folds]))}])


def ridge_b_vs(d, h) -> dict:
    X, y, t = d[BASE + HANDMADE].to_numpy(float), d[f"y{h}"].to_numpy(float), d["t"].to_numpy()
    s = deep.vol_scale(d)
    per_alpha = [[] for _ in ALPHAS]
    for tr, te in walk_forward(t, h):
        mu, sd, b0, betas = fit_path(X[tr], y[tr] / s[tr])
        for i, beta in enumerate(betas):
            per_alpha[i].append(score(y[te], (b0 + ((X[te] - mu) / sd) @ beta) * s[te]))
    return _result("ridge_b_vs", h, [{"params": {"alpha": float(a)}, "folds": f,
                                      "mean_r2_zero": float(np.mean([x["r2_zero"] for x in f]))}
                                     for a, f in zip(ALPHAS, per_alpha)])


def average(df, h, results: Path, log=print) -> dict:
    d = df.sort_values("t").reset_index(drop=True)
    F = d[deep.FEATURES].to_numpy(np.float64)
    y = d[f"y{h}"].to_numpy(np.float64)
    t = d["t"].to_numpy()
    q = d["queue_imb"].to_numpy(np.float64)
    rows = np.flatnonzero(~np.isnan(y) & deep.sequence_ok(t, deep.MAX_SEQ_S))
    chosen = {}
    for m in MEMBERS[1:]:
        r = json.loads((results / f"{m}_y{h}.json").read_text())
        chosen[m] = (r["chosen"], r["grid"][r["chosen"]]["params"])
    folds, members = [], {m: [] for m in MEMBERS}
    for k, (tr, te) in enumerate(walk_forward(t[rows], h), 1):
        tr, te = rows[tr], rows[te]
        beta, *_ = np.linalg.lstsq(_cubic(q[tr]), y[tr], rcond=None)
        preds = {"ref_f": _cubic(q[te]) @ beta}
        for m, (idx, cfg) in chosen.items():
            preds[m], _ = deep.train_and_predict(m.removeprefix("deep_"), cfg, F, y, t, tr, te, h,
                                                 seed=1000 * idx + k)
        for m in MEMBERS:
            members[m].append(score(y[te], preds[m])["r2_zero"])
        folds.append(score(y[te], np.mean([preds[m] for m in MEMBERS], axis=0)))
        log(f"  fold {k}: average {100 * folds[-1]['r2_zero']:.2f}%  "
            + "  ".join(f"{m} {100 * members[m][-1]:.2f}%" for m in MEMBERS))
    res = _result("avg_f_tanh_transformer", h, [{"params": {"members": list(MEMBERS), "weights": "equal"},
                                                 "folds": folds,
                                                 "mean_r2_zero": float(np.mean([f["r2_zero"] for f in folds]))}])
    res["member_r2_zero"] = members
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default="data/features")
    ap.add_argument("--results", default="reports/results")
    ap.add_argument("--skip-average", action="store_true")
    args = ap.parse_args(argv)
    df = add_regime_columns(load_dev(args.features))
    out = Path(args.results)
    for h in HORIZONS:
        d = usable_rows(df, h)
        todo = [f_vs(d, h), ridge_b_vs(d, h)]
        if not args.skip_average:
            print(f"{h} s: re-fitting the three members of the average ...")
            todo.append(average(df, h, out))
        for res in todo:
            (out / f"{res['model']}_y{h}.json").write_text(json.dumps(res, indent=1))
            r2 = [f["r2_zero"] * 100 for f in res["grid"][res["chosen"]]["folds"]]
            print(f"{h:>2} s {res['model']:<24} " + " ".join(f"{v:6.2f}" for v in r2) + f"  mean {np.mean(r2):6.2f}")


if __name__ == "__main__":
    main()
