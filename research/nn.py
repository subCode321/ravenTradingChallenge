"""Neural-network models (c) and (d) from DECISIONS.md, on the same folds and scores as ridge.

    python -m research.nn                          # both feature sets, both horizons
    python -m research.nn --sets c --horizons 5    # a part of it
    python -m research.nn --quick                  # 3 settings, for a smoke test

(c) network on the base feature set; (d) network on base + the two hand-made terms.

The model is a plain feed-forward network (multi-layer perceptron): standardised inputs,
1-3 hidden layers of ReLU units with dropout, one linear output, trained on squared error
with AdamW. The tuning budget matches ridge: 20 settings, drawn once with a fixed seed
from the grid below (depth, width, dropout, learning rate). Each setting is trained on
every fold's training rows and scored on its test rows; the setting with the best mean
R^2 against zero across folds is chosen, exactly as for ridge.

Early stopping: the last 15% of each fold's training rows (in time) are held back as a
validation set, with a purge of h seconds before them; training stops when validation loss
hasn't improved for PATIENCE epochs and the best weights are kept. The fold's test rows are
never used for training or stopping.

Development rows only: this module never reads the holdout.
Runs on a CPU (a few minutes per setting at full size) or on Colab; results are identical
in format to research.ridge: reports/results/nn_<c|d>_y<h>.json.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn

from .features import BASE, HANDMADE
from .metrics import score
from .split import HORIZONS, load_dev, usable_rows, walk_forward

GRID = {
    "layers": [1, 2, 3],
    "width": [16, 32, 64, 128],
    "dropout": [0.0, 0.1, 0.2, 0.3],
    "lr": [3e-4, 1e-3, 3e-3],
}
N_SETTINGS = 20
SETTINGS_SEED = 2026
WEIGHT_DECAY = 1e-4
BATCH = 512
MAX_EPOCHS = 40
PATIENCE = 4
VAL_SHARE = 0.15
CLIP_SD = 10.0          # standardised inputs clipped to +-10 sd, so one wild tick can't blow up training
FEATURE_SETS = {"c": BASE, "d": BASE + HANDMADE}
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"   # same model either way; GPU is just faster


def settings(n: int = N_SETTINGS, seed: int = SETTINGS_SEED) -> list[dict]:
    """The 20 settings, drawn once without replacement from GRID with a fixed seed."""
    allc = [dict(zip(GRID, v)) for v in itertools.product(*GRID.values())]
    pick = np.random.default_rng(seed).choice(len(allc), size=n, replace=False)
    return [allc[i] for i in sorted(pick)]


class MLP(nn.Module):
    def __init__(self, n_in: int, layers: int, width: int, dropout: float, bias0: float):
        super().__init__()
        mods, d = [], n_in
        for _ in range(layers):
            mods += [nn.Linear(d, width), nn.ReLU(), nn.Dropout(dropout)]
            d = width
        out = nn.Linear(d, 1)
        nn.init.zeros_(out.weight)          # start from "predict the training mean"
        nn.init.constant_(out.bias, bias0)
        self.net = nn.Sequential(*mods, out)

    def forward(self, x):
        return self.net(x).squeeze(-1)


def train_one(X, y, t, tr, cfg: dict, horizon: int, seed: int) -> tuple[MLP, callable, dict]:
    """Fit on rows tr (positions, time-ordered) with a purged validation tail for early stopping."""
    n_val = int(len(tr) * VAL_SHARE)
    val = tr[-n_val:]
    fit = tr[: len(tr) - n_val]
    fit = fit[t[fit] + horizon < t[val[0]]]                    # purge before the validation tail

    mu, sd = X[fit].mean(0), X[fit].std(0)
    sd[sd == 0] = 1.0
    prep = lambda A: torch.from_numpy(np.clip((A - mu) / sd, -CLIP_SD, CLIP_SD).astype(np.float32)).to(DEVICE)
    Xf, Xv = prep(X[fit]), prep(X[val])
    yf = torch.from_numpy(y[fit].astype(np.float32)).to(DEVICE)
    yv = torch.from_numpy(y[val].astype(np.float32)).to(DEVICE)

    torch.manual_seed(seed)
    g = torch.Generator().manual_seed(seed)
    model = MLP(X.shape[1], cfg["layers"], cfg["width"], cfg["dropout"], float(yf.mean())).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=WEIGHT_DECAY)
    lossf = nn.MSELoss()

    best, best_state, bad, epochs = np.inf, None, 0, 0
    for epoch in range(MAX_EPOCHS):
        model.train()
        for idx in torch.randperm(len(Xf), generator=g).to(DEVICE).split(BATCH):
            opt.zero_grad()
            loss = lossf(model(Xf[idx]), yf[idx])
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            v = float(lossf(model(Xv), yv))
        epochs = epoch + 1
        if v < best - 1e-6:
            best, bad = v, 0
            best_state = {k: p.detach().clone() for k, p in model.state_dict().items()}
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    model.load_state_dict(best_state)
    model.eval()
    return model, prep, {"epochs": epochs, "val_mse": best}


def predict(model, prep, X) -> np.ndarray:
    with torch.no_grad():
        return model(prep(X)).cpu().numpy().astype(np.float64)


def evaluate(df: pd.DataFrame, features: list[str], horizon: int, cfgs: list[dict], log=print) -> dict:
    d = usable_rows(df, horizon)
    X = d[features].to_numpy(np.float64)
    y = d[f"y{horizon}"].to_numpy(np.float64)
    t = d["t"].to_numpy()
    folds = walk_forward(t, horizon)

    grid = []
    for i, cfg in enumerate(cfgs):
        tic = time.time()
        fold_scores, fit_info = [], []
        for k, (tr, te) in enumerate(folds, 1):
            model, prep, info = train_one(X, y, t, tr, cfg, horizon, seed=1000 * i + k)
            fold_scores.append(score(y[te], predict(model, prep, X[te])))
            fit_info.append(info)
        mean_r2 = float(np.mean([f["r2_zero"] for f in fold_scores]))
        grid.append({"params": cfg, "folds": fold_scores, "fit": fit_info, "mean_r2_zero": mean_r2})
        log(f"  setting {i + 1:>2}/{len(cfgs)} {cfg}  mean R2_zero {100 * mean_r2:6.2f}%  "
            f"({time.time() - tic:.0f} s)")
    best = max(range(len(grid)), key=lambda j: grid[j]["mean_r2_zero"])
    fold_info = [{"fold": k, "train_rows": int(len(tr)), "test_rows": int(len(te))}
                 for k, (tr, te) in enumerate(folds, 1)]
    return {"horizon": horizon, "features": features, "folds": fold_info, "grid": grid, "chosen": best}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default="data/features")
    ap.add_argument("--out", default="reports/results")
    ap.add_argument("--sets", default="cd")
    ap.add_argument("--horizons", default=",".join(map(str, HORIZONS)))
    ap.add_argument("--quick", action="store_true", help="first 3 settings only (smoke test)")
    ap.add_argument("--threads", type=int, default=os.cpu_count())
    args = ap.parse_args(argv)
    torch.set_num_threads(args.threads)

    from .ridge import summary_line
    df = load_dev(args.features)
    cfgs = settings()[:3] if args.quick else settings()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for h in map(int, args.horizons.split(",")):
        for key in args.sets:
            print(f"\n--- network ({key}), {h} s horizon ---")
            res = evaluate(df, FEATURE_SETS[key], h, cfgs)
            res["model"] = f"nn_{key}"
            suffix = "_quick" if args.quick else ""
            (out / f"nn_{key}_y{h}{suffix}.json").write_text(json.dumps(res, indent=1))
            print(summary_line(f"nn ({key})", res))
    print(f"\nwritten to {out}/")


if __name__ == "__main__":
    main()
