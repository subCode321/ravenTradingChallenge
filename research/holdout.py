"""Score the frozen models on the holdout, once (brief: the final 20% is evaluated at the end).

    python -m research.holdout                # needs a "Freeze" heading in DECISIONS.md

For every model in FROZEN and each horizon, the setting chosen on the development folds
(reports/results/<model>_y<h>.json) is re-fitted on ALL development rows and scored on the
holdout rows. Networks keep their usual early stopping on the last 15% of the development
rows (purged by h). Sequence models and the regime inputs read the seconds just before each
holdout row, so development and holdout rows are put side by side (past data only; no
holdout label is ever used for fitting).

Uncertainty: a single holdout gives one number per model, so the key differences in R^2 are
given with a 90% moving-block bootstrap interval (30-minute blocks, 2000 resamples).
Writes reports/holdout.md and reports/holdout.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import deep, nn
from .features import BASE, HANDMADE
from .metrics import score
from .regime import add_regime_columns
from .ridge import FEATURE_SETS, fit_path
from .split import HORIZONS, MAX_SEQ_S, load_dev, load_holdout

FROZEN = ["ridge_a", "ridge_b", "nn_c", "nn_d", "ref_e", "ref_f",
          "deep_mlp_tanh_regime", "deep_transformer", "avg_f_tanh_transformer"]
LABEL = {"ridge_a": "(a) ridge, base", "ridge_b": "(b) ridge, base + hand-made",
         "nn_c": "(c) network, base", "nn_d": "(d) network, base + hand-made",
         "ref_e": "(e) queue imbalance, line", "ref_f": "(f) queue imbalance, curve",
         "deep_mlp_tanh_regime": "tanh network + regime inputs", "deep_transformer": "Transformer",
         "avg_f_tanh_transformer": "B: average of (f), tanh network, Transformer"}
PAIRS = [("nn_c", "ridge_a"), ("nn_d", "ridge_b"), ("nn_d", "ref_f"), ("ref_f", "ref_e"),
         ("deep_transformer", "ref_f"), ("deep_mlp_tanh_regime", "ref_f"), ("avg_f_tanh_transformer", "ref_f")]
BLOCK_S, N_BOOT, SEED = 1800, 2000, 11


def _chosen(results: Path, model: str, h: int) -> tuple[int, dict]:
    r = json.loads((results / f"{model}_y{h}.json").read_text())
    return r["chosen"], r["grid"][r["chosen"]]["params"]


def _poly(q, p):
    return np.column_stack([q ** k for k in range(p + 1)])


def predict_all(dev: pd.DataFrame, hold: pd.DataFrame, h: int, results: Path, models=FROZEN, log=print):
    d = add_regime_columns(pd.concat([dev.assign(_hold=False), hold.assign(_hold=True)], ignore_index=True))
    y = d[f"y{h}"].to_numpy(np.float64)
    t = d["t"].to_numpy()
    usable = ~np.isnan(y) & deep.sequence_ok(t, MAX_SEQ_S)
    tr = np.flatnonzero(usable & ~d["_hold"].to_numpy())
    te = np.flatnonzero(usable & d["_hold"].to_numpy())
    q = d["queue_imb"].to_numpy(np.float64)
    preds = {}
    needed = set(models) | ({"ref_f", "deep_mlp_tanh", "deep_transformer"} if "avg_f_tanh_transformer" in models else set())
    for m in [x for x in FROZEN + ["deep_mlp_tanh"] if x in needed and x != "avg_f_tanh_transformer"]:
        log(f"  {h} s: fitting {m} on {len(tr):,} development rows ...")
        if m.startswith("ridge_"):
            X = d[FEATURE_SETS[m[-1]]].to_numpy(np.float64)
            _, p = _chosen(results, m, h)
            mu, sd, b0, (beta,) = fit_path(X[tr], y[tr], [p["alpha"]])
            preds[m] = b0 + ((X[te] - mu) / sd) @ beta
        elif m.startswith("ref_"):
            power = 1 if m == "ref_e" else 3
            beta, *_ = np.linalg.lstsq(_poly(q[tr], power), y[tr], rcond=None)
            preds[m] = _poly(q[te], power) @ beta
        elif m.startswith("nn_"):
            X = d[nn.FEATURE_SETS[m[-1]]].to_numpy(np.float64)
            idx, p = _chosen(results, m, h)
            model, prep, _ = nn.train_one(X, y, t, tr, p, h, seed=1000 * idx + 1)
            preds[m] = nn.predict(model, prep, X[te])
        else:
            fam = m.removeprefix("deep_")
            F = d[deep.family_features(fam)].to_numpy(np.float64)
            idx, p = _chosen(results, m, h)
            preds[m], _ = deep.train_and_predict(fam, p, F, y, t, tr, te, h, seed=1000 * idx + 1)
    if "avg_f_tanh_transformer" in models:
        preds["avg_f_tanh_transformer"] = np.mean([preds["ref_f"], preds["deep_mlp_tanh"], preds["deep_transformer"]], axis=0)
    return {m: preds[m] for m in models}, y[te], t[te]


def block_bootstrap_diff(y, pa, pb, t, rng) -> tuple[float, float, float]:
    """R^2(a) - R^2(b) in pp, with a 90% interval from resampling 30-minute blocks."""
    blocks = (t - t.min()) // BLOCK_S
    ids = np.unique(blocks)
    ea, eb, yy = (y - pa) ** 2, (y - pb) ** 2, y ** 2
    sa = pd.Series(ea).groupby(blocks).sum().to_numpy()
    sb = pd.Series(eb).groupby(blocks).sum().to_numpy()
    sy = pd.Series(yy).groupby(blocks).sum().to_numpy()
    point = 100 * (sb.sum() - sa.sum()) / sy.sum()
    draws = rng.integers(0, len(ids), size=(N_BOOT, len(ids)))
    boot = 100 * (sb[draws].sum(1) - sa[draws].sum(1)) / sy[draws].sum(1)
    lo, hi = np.percentile(boot, [5, 95])
    return float(point), float(lo), float(hi)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default="data/features")
    ap.add_argument("--results", default="reports/results")
    ap.add_argument("--decisions", default="DECISIONS.md")
    ap.add_argument("--out", default="reports")
    args = ap.parse_args(argv)
    dev, hold = load_dev(args.features), load_holdout(args.features, args.decisions)   # refuses without Freeze
    rng = np.random.default_rng(SEED)
    out, lines = {}, ["# Holdout results (scored once)", "",
                      f"Holdout: {pd.Timestamp(hold.t.min(), unit='s')} to {pd.Timestamp(hold.t.max(), unit='s')} UTC. "
                      "Each model was re-fitted on all development rows with the setting chosen on the "
                      "development folds, then scored here once.", ""]
    for h in HORIZONS:
        preds, y, t = predict_all(dev, hold, h, Path(args.results))
        Path(args.out).mkdir(parents=True, exist_ok=True)
        np.savez(Path(args.out) / f"holdout_preds_y{h}.npz", y=y, t=t, **preds)   # for the notebook's charts
        out[h] = {"n": int(len(y)), "models": {m: score(y, p) for m, p in preds.items()}, "pairs": {}}
        lines += [f"## {h} s horizon ({len(y):,} rows)", "",
                  "| Model | R² vs zero % | IC | Dir. acc. >1 bp | RMSE bp |", "|---|---|---|---|---|"]
        for m, s in out[h]["models"].items():
            lines.append(f"| {LABEL[m]} | {100 * s['r2_zero']:.2f} | {s['ic']:.3f} | {s['dir_acc_1bp']:.3f} | {s['rmse']:.2f} |")
        lines += ["", "Differences in R² (percentage points), 90% block-bootstrap interval:", "",
                  "| Comparison | Difference | 90% interval |", "|---|---|---|"]
        for a, b in PAIRS:
            pt, lo, hi = block_bootstrap_diff(y, preds[a], preds[b], t, rng)
            out[h]["pairs"][f"{a}-{b}"] = {"diff_pp": pt, "lo": lo, "hi": hi}
            lines.append(f"| {LABEL[a]} − {LABEL[b]} | {pt:+.2f} | {lo:+.2f} to {hi:+.2f} |")
        lines.append("")
    Path(args.out).mkdir(parents=True, exist_ok=True)
    (Path(args.out) / "holdout.json").write_text(json.dumps(out, indent=1))
    (Path(args.out) / "holdout.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
