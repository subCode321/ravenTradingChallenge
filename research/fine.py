"""Model C (DECISIONS.md, entry 9): a Transformer over the last 2 s in 100 ms buckets,
joined with the per-second features. Also the B2 average.

    python -m research.fine                      # 20 settings, both horizons (GPU recommended)
    python -m research.fine --quick --horizons 5 # smoke test
    python -m research.fine --b2                 # B2 = mean of the entry-8 members + C (needs saved predictions)

Inputs per row: a (20 buckets x 7) sub-second sequence (research.features_fine) and the 20
per-second features. The encoder reads the sequence; its state at the latest bucket is
concatenated with the per-second features and passed to a two-layer head.
Rows, folds, scores and early stopping are the same as every other model (deep.py rules).
The chosen setting's test predictions are saved (preds_<model>_y<h>.npz) for the average.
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

from .deep import BATCH, CLIP_SD, DEVICE, MAX_EPOCHS, PATIENCE, VAL_SHARE, WEIGHT_DECAY, sequence_ok
from .features import BASE, HANDMADE
from .features_fine import FINE, FINE_DEV, WINDOW, fine_columns
from .metrics import score
from .split import HORIZONS, MAX_SEQ_S, load_dev, walk_forward

SECOND = BASE + HANDMADE
GRID = {"d_model": [16, 32, 64], "heads": [2, 4], "layers": [1, 2], "dropout": [0.1, 0.3, 0.5],
        "lr": [3e-4, 1e-3, 3e-3]}
N_SETTINGS = 20


def settings(n=N_SETTINGS) -> list[dict]:
    allc = [dict(zip(GRID, v)) for v in itertools.product(*GRID.values())]
    pick = np.random.default_rng(2026 + sum(map(ord, "fine"))).choice(len(allc), n, replace=False)
    return [allc[i] for i in sorted(pick)]


class FineModel(nn.Module):
    def __init__(self, cfg, n_fine: int, n_second: int, bias0: float):
        super().__init__()
        d = cfg["d_model"]
        self.inp = nn.Linear(n_fine, d)
        self.pos = nn.Parameter(torch.zeros(1, WINDOW, d))
        layer = nn.TransformerEncoderLayer(d, cfg["heads"], 2 * d, cfg["dropout"], batch_first=True, norm_first=True)
        self.enc = nn.TransformerEncoder(layer, cfg["layers"], enable_nested_tensor=False)
        self.norm = nn.LayerNorm(d)
        self.head = nn.Sequential(nn.Linear(d + n_second, 2 * d), nn.GELU(), nn.Dropout(cfg["dropout"]))
        self.out = nn.Linear(2 * d, 1)
        nn.init.zeros_(self.out.weight)
        nn.init.constant_(self.out.bias, bias0)

    def forward(self, seq, vec):
        h = self.norm(self.enc(self.inp(seq) + self.pos)[:, -1])
        return self.out(self.head(torch.cat([h, vec], dim=1))).squeeze(-1)


def load(features_dir) -> pd.DataFrame:
    dev = load_dev(features_dir)
    fine = pd.read_parquet(Path(features_dir) / FINE_DEV)
    return dev.merge(fine, on="t", how="left").sort_values("t").reset_index(drop=True)


def _std(A, fit):
    mu, sd = np.nanmean(A[fit], 0), np.nanstd(A[fit], 0)
    sd[~(sd > 0)] = 1.0
    return np.clip(np.nan_to_num((A - mu) / sd), -CLIP_SD, CLIP_SD).astype(np.float32)


def train_fold(cfg, S, V, y, t, tr, te, horizon, seed):
    n_val = int(len(tr) * VAL_SHARE)
    val, fit = tr[-n_val:], tr[: len(tr) - n_val]
    fit = fit[t[fit] + horizon < t[val[0]]]
    n, k = S.shape[0], len(FINE)
    Sz = torch.from_numpy(_std(S, fit).reshape(n, WINDOW, k)).to(DEVICE)    # per bucket-and-feature scaling
    Vz = torch.from_numpy(_std(V, fit)).to(DEVICE)
    yt = torch.from_numpy(np.nan_to_num(y).astype(np.float32)).to(DEVICE)
    torch.manual_seed(seed)
    g = torch.Generator().manual_seed(seed)
    model = FineModel(cfg, k, V.shape[1], float(y[fit].mean())).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=WEIGHT_DECAY)
    lossf = nn.MSELoss()
    fit_t, val_t = torch.from_numpy(fit).to(DEVICE), torch.from_numpy(val).to(DEVICE)

    def predict(pos):
        model.eval()
        with torch.no_grad():
            return torch.cat([model(Sz[p], Vz[p]) for p in pos.split(4096)])

    best, best_state, bad, epochs = np.inf, None, 0, 0
    for epoch in range(MAX_EPOCHS):
        model.train()
        for b in fit_t[torch.randperm(len(fit_t), generator=g).to(DEVICE)].split(BATCH):
            opt.zero_grad()
            loss = lossf(model(Sz[b], Vz[b]), yt[b])
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
        v = float(lossf(predict(val_t), yt[val_t]))
        epochs = epoch + 1
        if v < best - 1e-6:
            best, bad = v, 0
            best_state = {kk: p.detach().clone() for kk, p in model.state_dict().items()}
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    model.load_state_dict(best_state)
    return predict(torch.from_numpy(te).to(DEVICE)).cpu().numpy().astype(np.float64), {"epochs": epochs, "val_mse": best}


def evaluate(d: pd.DataFrame, horizon: int, cfgs, log=print):
    S = d[fine_columns()].to_numpy(np.float64)
    V = d[SECOND].to_numpy(np.float64)
    y = d[f"y{horizon}"].to_numpy(np.float64)
    t = d["t"].to_numpy()
    rows = np.flatnonzero(~np.isnan(y) & sequence_ok(t, MAX_SEQ_S))             # same rows as all models
    folds = [(rows[tr], rows[te]) for tr, te in walk_forward(t[rows], horizon)]
    grid, preds = [], []
    for i, cfg in enumerate(cfgs):
        tic = time.time()
        sc, info, pr = [], [], []
        for k, (tr, te) in enumerate(folds, 1):
            p, inf = train_fold(cfg, S, V, y, t, tr, te, horizon, seed=1000 * i + k)
            sc.append(score(y[te], p)); info.append(inf); pr.append(p)
        grid.append({"params": cfg, "folds": sc, "fit": info, "mean_r2_zero": float(np.mean([s["r2_zero"] for s in sc]))})
        preds.append(pr)
        log(f"  setting {i + 1:>2}/{len(cfgs)} {cfg}  mean R2_zero {100 * grid[-1]['mean_r2_zero']:6.2f}%  ({time.time() - tic:.0f} s)")
    best = max(range(len(grid)), key=lambda j: grid[j]["mean_r2_zero"])
    res = {"model": "deep_fine", "horizon": horizon, "features": {"fine": FINE, "second": SECOND},
           "folds": [{"fold": k, "train_rows": int(len(tr)), "test_rows": int(len(te))} for k, (tr, te) in enumerate(folds, 1)],
           "grid": grid, "chosen": best}
    test_t = [t[te] for _, te in folds]
    return res, preds[best], test_t


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default="data/features")
    ap.add_argument("--out", default="reports/results")
    ap.add_argument("--horizons", default=",".join(map(str, HORIZONS)))
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--b2", action="store_true", help="only compute B2 from saved predictions")
    ap.add_argument("--threads", type=int, default=os.cpu_count())
    args = ap.parse_args(argv)
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    if args.b2:
        from .combine import b2
        for h in map(int, args.horizons.split(",")):
            b2(out, h)
        return
    torch.set_num_threads(args.threads)
    d = load(args.features)
    if d[fine_columns()].isna().all(axis=1).mean() > 0.01:
        raise SystemExit(f"{FINE_DEV} does not cover the development rows: rebuild it with research.features_fine")
    cfgs = settings()[:2] if args.quick else settings()
    print(f"device: {DEVICE}")
    for h in map(int, args.horizons.split(",")):
        print(f"\n--- model C (100 ms view), {h} s ---")
        res, pr, test_t = evaluate(d, h, cfgs)
        sfx = "_quick" if args.quick else ""
        (out / f"deep_fine_y{h}{sfx}.json").write_text(json.dumps(res, indent=1))
        np.savez(out / f"preds_deep_fine_y{h}{sfx}.npz", **{f"t{k}": tt for k, tt in enumerate(test_t)},
                 **{f"p{k}": p for k, p in enumerate(pr)})
        ch = res["grid"][res["chosen"]]
        r2 = [f["r2_zero"] * 100 for f in ch["folds"]]
        print(f"best {ch['params']}  R2_zero % per fold: " + " ".join(f"{v:.2f}" for v in r2) + f"  mean {np.mean(r2):.2f}")


if __name__ == "__main__":
    main()
