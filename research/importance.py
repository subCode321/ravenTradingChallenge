"""Permutation importance (DECISIONS.md, entries 3 and 5): which inputs do the models use?

    python -m research.importance                         # ridge (b), network (d), mlp_tanh
    python -m research.importance --results reports/results --horizons 5

For each model, horizon and fold: refit the model's chosen setting on the fold's training rows
(same seeds as in the search, so the baseline reproduces the reported score), score it on the
fold's test rows, then shuffle one input's values across the test rows and score again without
retraining. The drop in R^2 against zero (percentage points) is that input's importance.
Repeated with N_SHUFFLES different shuffles per fold.

Inputs that carry the same information are also shuffled together, with one shared
permutation (GROUPS), because shuffling one of them alone lets the model lean on the others.

Development rows only. Writes reports/importance.md and reports/importance.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from . import deep, nn
from .features import BASE, HANDMADE
from .metrics import r2_zero
from .ridge import fit_path
from .split import HORIZONS, load_dev, usable_rows, walk_forward

N_SHUFFLES = 5
SEED = 7
GROUPS = {"imbalance group": ["queue_imb", "depth_imb", "queue_imb_cubed", "imb_per_move"]}
FEATURES = BASE + HANDMADE


def _chosen(results: Path, name: str, h: int) -> tuple[int, dict]:
    r = json.loads((results / f"{name}_y{h}.json").read_text())
    return r["chosen"], r["grid"][r["chosen"]]["params"]


def _units() -> list[tuple[str, list[int]]]:
    units = [(f, [FEATURES.index(f)]) for f in FEATURES]
    units += [(g, [FEATURES.index(c) for c in cols]) for g, cols in GROUPS.items()]
    return units


def _shuffle_scores(base_X, rows_te, y_te, predict, rng) -> dict[str, list[float]]:
    """predict(X_full) -> predictions at rows_te. Returns drop in R^2 (pp) per unit, per shuffle."""
    base = r2_zero(y_te, predict(base_X))
    out = {}
    for name, cols in _units():
        drops = []
        for _ in range(N_SHUFFLES):
            perm = rng.permutation(len(rows_te))
            X = base_X.copy()
            X[np.ix_(rows_te, cols)] = base_X[np.ix_(rows_te[perm], cols)]
            drops.append(100 * (base - r2_zero(y_te, predict(X))))
        out[name] = drops
    return {"_base": [100 * base], **out}


def run_model(df, model: str, h: int, results: Path, rng) -> dict:
    per_fold = []
    if model in ("ridge_b", "nn_d"):
        d = usable_rows(df, h)
        X = d[FEATURES].to_numpy(np.float64)
        y = d[f"y{h}"].to_numpy(np.float64)
        t = d["t"].to_numpy()
        idx, params = _chosen(results, model, h)
        for k, (tr, te) in enumerate(walk_forward(t, h), 1):
            if model == "ridge_b":
                mu, sd, b0, (beta,) = fit_path(X[tr], y[tr], [params["alpha"]])
                predict = lambda Xf, te=te: b0 + ((Xf[te] - mu) / sd) @ beta
            else:
                m, prep, _ = nn.train_one(X, y, t, tr, params, h, seed=1000 * idx + k)
                predict = lambda Xf, te=te, m=m, prep=prep: nn.predict(m, prep, Xf[te])
            per_fold.append(_shuffle_scores(X, te, y[te], predict, rng))
    else:                                                   # an MLP family of research.deep
        family = model.removeprefix("deep_")
        d = df.sort_values("t").reset_index(drop=True)
        F = d[FEATURES].to_numpy(np.float64)
        y = d[f"y{h}"].to_numpy(np.float64)
        t = d["t"].to_numpy()
        rows = np.flatnonzero(~np.isnan(y) & deep.sequence_ok(t, deep.MAX_SEQ_S))
        idx, params = _chosen(results, model, h)
        for k, (tr, te) in enumerate(walk_forward(t[rows], h), 1):
            tr, te = rows[tr], rows[te]
            _, _, predictor = deep.train_and_predict(family, params, F, y, t, tr, te, h,
                                                     seed=1000 * idx + k, return_predictor=True)
            per_fold.append(_shuffle_scores(F, te, y[te], predictor, rng))
    keys = per_fold[0].keys()
    return {k: {"mean": float(np.mean([np.mean(f[k]) for f in per_fold])),
                "sd": float(np.std([v for f in per_fold for v in f[k]])),
                "per_fold": [float(np.mean(f[k])) for f in per_fold]} for k in keys}


def to_markdown(res: dict) -> str:
    lines = ["# Which inputs do the models use? (permutation importance)", "",
             "Drop in R² against zero (percentage points) when one input is shuffled on the test rows,",
             f"averaged over the 5 folds and {N_SHUFFLES} shuffles per fold (± spread across all of them).",
             "Development data only. Bigger drop = the model relies on it more. Near 0 = unused.", ""]
    for h, models in res.items():
        names = list(models)
        lines += [f"## {h} s horizon", "",
                  "| Input | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|",
                  "| *R² with nothing shuffled* | " + " | ".join(f"*{models[m]['_base']['mean']:.2f}*" for m in names) + " |"]
        order = sorted((k for k in models[names[-1]] if k != "_base"),
                       key=lambda k: -models[names[-1]][k]["mean"])
        for k in order:
            lines.append(f"| {'**' + k + '**' if k in GROUPS else k} | "
                         + " | ".join(f"{models[m][k]['mean']:+.3f} ± {models[m][k]['sd']:.3f}" for m in names) + " |")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default="data/features")
    ap.add_argument("--results", default="reports/results")
    ap.add_argument("--models", default="ridge_b,nn_d,deep_mlp_tanh")
    ap.add_argument("--horizons", default=",".join(map(str, HORIZONS)))
    ap.add_argument("--out", default="reports")
    args = ap.parse_args(argv)
    df = load_dev(args.features)
    rng = np.random.default_rng(SEED)
    res = {}
    for h in map(int, args.horizons.split(",")):
        res[h] = {}
        for m in args.models.split(","):
            print(f"{h} s: {m} ...", flush=True)
            res[h][m] = run_model(df, m, h, Path(args.results), rng)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "importance.json").write_text(json.dumps(res, indent=1))
    text = to_markdown(res)
    (out / "importance.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
