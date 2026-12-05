"""Transformer with a multi-horizon decoder (DECISIONS.md, entry 7). 5 s target only.

    python -m research.multihorizon                 # 16 settings: 4 learning rates x 4 schedules
    python -m research.multihorizon --quick         # 2 settings, smoke test

Encoder: the best Transformer of entry 3 (10 s look-back, width 32, 4 heads, 2 layers,
dropout 0.3), reading the engineered features. Decoder: one layer with 6 learned queries,
one per horizon 5..10 s, cross-attending to the encoder output; each gives that horizon's
predicted spot move. Loss: mean of the six squared errors. Batch 128.

The 5 s forecast = weighted average of the six outputs with FIXED weights 6:5:4:3:2:1 (sum 1),
so 5 s counts most; the training loss uses the same weights (DECISIONS 7, correction).
Validation is checked CHECKS_PER_EPOCH times per pass so early stopping can stop inside an
epoch. The plain 5 s output is kept as "head5" for comparison.

Labels for 6..10 s: y_k(t) = y5(t) + sum of spot 1-second returns at t+6..t+k (rows must exist).
Leakage guard: purge 10 s before the validation slice and before each test fold.
Development rows only. Writes reports/results/deep_transformer_mh_y5.json (same format).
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

from .deep import DEVICE, Inputs, sequence_ok
from .features import BASE, HANDMADE
from .metrics import score
from .split import MAX_SEQ_S, load_dev, walk_forward

FEATURES = BASE + HANDMADE
HORIZONS_MH = list(range(5, 11))
TARGET = 5
ENCODER = {"seq_len": 10, "d_model": 32, "heads": 4, "layers": 2, "dropout": 0.3}
BATCH = 128
MAX_EPOCHS = 40
PATIENCE = 4
VAL_SHARE = 0.15
WEIGHT_DECAY = 1e-4
WEIGHTS = np.array([6, 5, 4, 3, 2, 1], dtype=np.float64) / 21     # 5 s ... 10 s
CHECKS_PER_EPOCH = 4
PATIENCE_CHECKS = 6                                                  # 1.5 passes without improvement
GRID = {"lr": [1e-4, 3e-4, 1e-3, 3e-3], "schedule": ["constant", "cosine", "warmup_cosine", "plateau"]}


def settings() -> list[dict]:
    return [dict(zip(GRID, v)) for v in itertools.product(*GRID.values())]


def horizon_targets(d: pd.DataFrame) -> np.ndarray:
    """(n, 6) array of spot moves to 5..10 s; NaN where a needed future second is missing."""
    t = d["t"].to_numpy()
    r = pd.Series(d["spot_move_1"].to_numpy(np.float64), index=t)
    full = r.reindex(np.arange(t.min(), t.max() + 12))
    Y = np.full((len(d), len(HORIZONS_MH)), np.nan)
    Y[:, 0] = d["y5"].to_numpy(np.float64)
    acc = Y[:, 0].copy()
    for j, k in enumerate(HORIZONS_MH[1:], 1):
        acc = acc + full.reindex(t + k).to_numpy()
        Y[:, j] = acc
    return Y


class MHTransformer(nn.Module):
    def __init__(self, n_in: int, bias0: np.ndarray, enc=ENCODER):
        super().__init__()
        d = enc["d_model"]
        self.inp = nn.Linear(n_in, d)
        self.pos = nn.Parameter(torch.zeros(1, enc["seq_len"], d))
        el = nn.TransformerEncoderLayer(d, enc["heads"], 2 * d, enc["dropout"], batch_first=True, norm_first=True)
        self.enc = nn.TransformerEncoder(el, enc["layers"], enable_nested_tensor=False)
        self.queries = nn.Parameter(torch.randn(1, len(HORIZONS_MH), d) * 0.02)   # one per horizon
        dl = nn.TransformerDecoderLayer(d, enc["heads"], 2 * d, enc["dropout"], batch_first=True, norm_first=True)
        self.dec = nn.TransformerDecoder(dl, 1)
        self.norm = nn.LayerNorm(d)
        self.head = nn.Linear(d, 1)
        nn.init.zeros_(self.head.weight)
        self.bias = nn.Parameter(torch.tensor(bias0, dtype=torch.float32))     # per-horizon mean

    def forward(self, x):                                  # x: (batch, seq, features) -> (batch, 6)
        mem = self.enc(self.inp(x) + self.pos)
        # Each horizon query starts from the encoder state at the latest second (where nearly all
        # the signal is) plus a learned horizon embedding, then reads the rest via cross-attention.
        q = self.queries + mem[:, -1:, :]
        out = self.dec(q, mem)
        return self.head(self.norm(out)).squeeze(-1) + self.bias


def _scheduler(opt, kind: str, steps_per_epoch: int):
    total = MAX_EPOCHS * steps_per_epoch
    if kind == "constant":
        return None, False
    if kind == "cosine":
        return torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=total), False
    if kind == "warmup_cosine":
        warm = steps_per_epoch
        f = lambda s: (s + 1) / warm if s < warm else 0.5 * (1 + np.cos(np.pi * (s - warm) / max(1, total - warm)))
        return torch.optim.lr_scheduler.LambdaLR(opt, f), False
    if kind == "plateau":
        return torch.optim.lr_scheduler.ReduceLROnPlateau(opt, factor=0.5, patience=1), True
    raise ValueError(kind)


def train_fold(cfg, F, Y, t, rows_tr, rows_te, seed):
    hmax = max(HORIZONS_MH)
    rows_tr = rows_tr[~np.isnan(Y[rows_tr]).any(1)]          # training needs all six labels
    n_val = int(len(rows_tr) * VAL_SHARE)
    val, fit = rows_tr[-n_val:], rows_tr[: len(rows_tr) - n_val]
    fit = fit[t[fit] + hmax < t[val[0]]]                     # 10 s purge before validation

    mu, sd = F[fit].mean(0), F[fit].std(0)
    sd[sd == 0] = 1.0
    inputs = Inputs(F, mu, sd, ENCODER["seq_len"])
    Yt = torch.from_numpy(np.nan_to_num(Y).astype(np.float32)).to(DEVICE)

    torch.manual_seed(seed)
    g = torch.Generator().manual_seed(seed)
    model = MHTransformer(F.shape[1], Y[fit].mean(0)).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=WEIGHT_DECAY)
    fit_t, val_t = torch.from_numpy(fit).to(DEVICE), torch.from_numpy(val).to(DEVICE)
    steps = int(np.ceil(len(fit) / BATCH))
    sched, on_plateau = _scheduler(opt, cfg["schedule"], steps)
    wt = torch.tensor(WEIGHTS, dtype=torch.float32, device=DEVICE)
    lossf = lambda p, y: (((p - y) ** 2) * wt).sum(1).mean()          # horizon-weighted squared error
    check_every = max(1, steps // CHECKS_PER_EPOCH)

    def predict(pos):
        model.eval()
        with torch.no_grad():
            return torch.cat([model(inputs(p)) for p in pos.split(4096)])

    best, best_state, bad, checks, stop = np.inf, None, 0, 0, False
    for epoch in range(MAX_EPOCHS):
        for i, b in enumerate(fit_t[torch.randperm(len(fit_t), generator=g).to(DEVICE)].split(BATCH), 1):
            model.train()
            opt.zero_grad()
            loss = lossf(model(inputs(b)), Yt[b])
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            if sched is not None and not on_plateau:
                sched.step()
            if i % check_every == 0 or i == steps:                     # validation inside the epoch
                checks += 1
                v = float(lossf(predict(val_t), Yt[val_t]))
                if on_plateau:
                    sched.step(v)
                if v < best - 1e-6:
                    best, bad = v, 0
                    best_state = {k: p.detach().clone() for k, p in model.state_dict().items()}
                else:
                    bad += 1
                    if bad >= PATIENCE_CHECKS:
                        stop = True
                        break
        if stop:
            break
    model.load_state_dict(best_state)

    P_te = predict(torch.from_numpy(rows_te).to(DEVICE)).cpu().numpy().astype(np.float64)
    return P_te @ WEIGHTS, P_te[:, 0], {"checks": checks, "best_check": checks - bad, "val_loss": best}


def evaluate(df, cfgs, log=print) -> dict:
    d = df.sort_values("t").reset_index(drop=True)
    F = d[FEATURES].to_numpy(np.float64)
    Y = horizon_targets(d)
    t = d["t"].to_numpy()
    y = Y[:, 0]
    rows = np.flatnonzero(~np.isnan(y) & sequence_ok(t, MAX_SEQ_S))       # same test rows as all models
    folds = []
    for tr, te in walk_forward(t[rows], TARGET):
        tr, te = rows[tr], rows[te]
        tr = tr[t[tr] + max(HORIZONS_MH) < t[te[0]]]                       # 10 s purge before the test fold
        folds.append((tr, te))
    grid = []
    for i, cfg in enumerate(cfgs):
        tic = time.time()
        sc, sc5, info = [], [], []
        for k, (tr, te) in enumerate(folds, 1):
            p, p5, inf = train_fold(cfg, F, Y, t, tr, te, seed=1000 * i + k)
            sc.append(score(y[te], p)); sc5.append(score(y[te], p5)); info.append(inf)
        m = float(np.mean([s["r2_zero"] for s in sc]))
        grid.append({"params": cfg, "folds": sc, "folds_head5": sc5, "fit": info, "mean_r2_zero": m,
                     "mean_r2_zero_head5": float(np.mean([s["r2_zero"] for s in sc5]))})
        log(f"  setting {i + 1:>2}/{len(cfgs)} {cfg}  weighted {100 * m:5.2f}%  "
            f"5 s head {100 * grid[-1]['mean_r2_zero_head5']:5.2f}%  ({time.time() - tic:.0f} s)")
    best = max(range(len(grid)), key=lambda j: grid[j]["mean_r2_zero"])
    return {"model": "deep_transformer_mh", "horizon": TARGET, "features": FEATURES, "encoder": ENCODER,
            "batch": BATCH, "folds": [{"fold": k, "train_rows": int(len(tr)), "test_rows": int(len(te))}
                                      for k, (tr, te) in enumerate(folds, 1)],
            "grid": grid, "chosen": best}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default="data/features")
    ap.add_argument("--out", default="reports/results")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--threads", type=int, default=os.cpu_count())
    args = ap.parse_args(argv)
    torch.set_num_threads(args.threads)
    df = load_dev(args.features)
    if "spot_move_1" not in df:
        raise SystemExit("features file has no spot_move_1: rebuild it with the current research.features")
    cfgs = settings()[:2] if args.quick else settings()
    print(f"device: {DEVICE}")
    res = evaluate(df, cfgs)
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    (out / f"deep_transformer_mh_y5{'_quick' if args.quick else ''}.json").write_text(json.dumps(res, indent=1))
    ch = res["grid"][res["chosen"]]
    r2 = [f["r2_zero"] * 100 for f in ch["folds"]]
    print(f"\nbest: {ch['params']}  R2_zero % per fold: " + " ".join(f"{v:.2f}" for v in r2)
          + f"  mean {np.mean(r2):.2f} (5 s head alone {100 * ch['mean_r2_zero_head5']:.2f})")
    print("weights on the 5..10 s outputs:", WEIGHTS.round(3).tolist())
    print("best validation check per fold (4 checks = 1 pass):", [f["best_check"] for f in ch["fit"]])


if __name__ == "__main__":
    main()
