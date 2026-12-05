"""Extra model families (DECISIONS.md, entry 3): other activations, higher dropout, RNN, Transformer.

    python -m research.deep --family mlp_gelu            # one family, both horizons
    python -m research.deep --family rnn --horizons 5
    python -m research.deep --list                       # the families and their grids
    python -m research.deep --family transformer --quick # 2 settings, smoke test

Added after the first fold results, so these are exploratory: the pre-registered test is
(a)-(d) in research.ridge / research.nn. Rules carried over unchanged:
- every family gets exactly 20 settings, drawn once from its grid with a fixed seed;
- the same 5 purged walk-forward folds, scores and early-stopping rule as research.nn;
- feature set: base + hand-made terms (the set used by the best ridge, (b));
- development rows only; the holdout is never read here.

Families
- mlp_<act>: the feed-forward network of research.nn with activation <act> and dropout up to 0.5.
- rnn: a GRU or LSTM reading the last L seconds of feature vectors (L = 10, 30 or 60).
- transformer: a small Transformer encoder over the same last-L-seconds sequence.
- rnn_raw, transformer_raw (DECISIONS 4): the same two models and the same 20 settings, but
  each second's input is only the raw 1-second returns of spot, Binance perp and Bybit perp,
  plus queue imbalance: no engineered windows.
Sequence models only use a row if all L seconds before it are present (no gap inside).

Results: reports/results/deep_<family>_y<h>.json, same format as ridge and nn.
Runs on CPU; the sequence families are much faster on a GPU (Colab: Runtime > GPU).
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

from .features import BASE, HANDMADE, RAW
from .metrics import score
from .split import HORIZONS, MAX_SEQ_S, load_dev, walk_forward

FEATURES = BASE + HANDMADE
N_SETTINGS = 20
WEIGHT_DECAY = 1e-4
BATCH = 512
MAX_EPOCHS = 40
PATIENCE = 4
VAL_SHARE = 0.15
CLIP_SD = 10.0
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

ACTS = {"relu": nn.ReLU, "leaky_relu": lambda: nn.LeakyReLU(0.05), "gelu": nn.GELU,
        "elu": nn.ELU, "silu": nn.SiLU, "tanh": nn.Tanh}
MLP_GRID = {"layers": [1, 2, 3], "width": [16, 32, 64, 128],
            "dropout": [0.0, 0.1, 0.2, 0.3, 0.4, 0.5], "lr": [3e-4, 1e-3, 3e-3]}
GRIDS = {f"mlp_{a}": MLP_GRID for a in ACTS}
GRIDS["rnn"] = {"cell": ["gru", "lstm"], "seq_len": [10, 30, 60], "hidden": [16, 32, 64],
                "layers": [1, 2], "dropout": [0.0, 0.2, 0.4], "lr": [3e-4, 1e-3]}
GRIDS["transformer"] = {"seq_len": [10, 30, 60], "d_model": [16, 32, 64], "heads": [2, 4],
                        "layers": [1, 2], "dropout": [0.1, 0.3, 0.5], "lr": [3e-4, 1e-3]}
# DECISIONS 4: the same sequence models on raw 1-second returns + queue imbalance only.
# They reuse the grid *and the exact 20 settings* of their engineered-feature twin.
GRIDS["rnn_raw"] = GRIDS["rnn"]
# DECISIONS 6: the tanh network plus slow regime inputs, same 20 settings as mlp_tanh.
GRIDS["mlp_tanh_regime"] = MLP_GRID
# DECISIONS 8: volatility-scaled targets, same 20 settings as the unscaled twin.
GRIDS["mlp_tanh_vs"] = MLP_GRID
GRIDS["transformer_vs"] = GRIDS["transformer"]
VOL_FLOOR = 0.5


def vol_scale(df) -> np.ndarray:
    """s = max(rv_15m, 0.5 bp); df must carry rv_15m (research.regime.add_regime_columns)."""
    return np.maximum(df["rv_15m"].to_numpy(np.float64), VOL_FLOOR)
GRIDS["transformer_raw"] = GRIDS["transformer"]


def family_features(family: str) -> list[str]:
    if family.endswith("_raw"):
        return RAW
    if family.endswith("_regime"):
        from .regime import REGIME_INPUTS
        return FEATURES + REGIME_INPUTS
    return FEATURES


def base_family(family: str) -> str:
    return family.removesuffix("_raw").removesuffix("_regime").removesuffix("_vs")


def settings(family: str, n: int = N_SETTINGS) -> list[dict]:
    grid = GRIDS[family]
    allc = [dict(zip(grid, v)) for v in itertools.product(*grid.values())]
    base = base_family(family)                           # *_raw / *_regime twins draw the same settings
    seed = 2026 + sum(map(ord, base))                    # fixed, different per family
    pick = np.random.default_rng(seed).choice(len(allc), size=min(n, len(allc)), replace=False)
    return [allc[i] for i in sorted(pick)]


# --------------------------------------------------------------------------- models

def _head(d: int, bias0: float) -> nn.Linear:
    out = nn.Linear(d, 1)
    nn.init.zeros_(out.weight)                           # start from "predict the training mean"
    nn.init.constant_(out.bias, bias0)
    return out


class MLP(nn.Module):
    def __init__(self, n_in, cfg, act, bias0):
        super().__init__()
        mods, d = [], n_in
        for _ in range(cfg["layers"]):
            mods += [nn.Linear(d, cfg["width"]), ACTS[act](), nn.Dropout(cfg["dropout"])]
            d = cfg["width"]
        self.net = nn.Sequential(*mods, _head(d, bias0))

    def forward(self, x):
        return self.net(x).squeeze(-1)


class RNN(nn.Module):
    def __init__(self, n_in, cfg, bias0):
        super().__init__()
        cls = nn.GRU if cfg["cell"] == "gru" else nn.LSTM
        self.rnn = cls(n_in, cfg["hidden"], num_layers=cfg["layers"], batch_first=True,
                       dropout=cfg["dropout"] if cfg["layers"] > 1 else 0.0)
        self.drop = nn.Dropout(cfg["dropout"])
        self.head = _head(cfg["hidden"], bias0)

    def forward(self, x):                                # x: (batch, seq_len, features)
        out, _ = self.rnn(x)
        return self.head(self.drop(out[:, -1])).squeeze(-1)


class Transformer(nn.Module):
    def __init__(self, n_in, cfg, bias0):
        super().__init__()
        d = cfg["d_model"]
        self.inp = nn.Linear(n_in, d)
        self.pos = nn.Parameter(torch.zeros(1, cfg["seq_len"], d))     # learned position, per second back
        layer = nn.TransformerEncoderLayer(d, cfg["heads"], dim_feedforward=2 * d, dropout=cfg["dropout"],
                                           batch_first=True, norm_first=True)
        self.enc = nn.TransformerEncoder(layer, cfg["layers"], enable_nested_tensor=False)
        self.norm = nn.LayerNorm(d)
        self.head = _head(d, bias0)

    def forward(self, x):
        h = self.enc(self.inp(x) + self.pos)
        return self.head(self.norm(h[:, -1])).squeeze(-1)


def make_model(family: str, n_in: int, cfg: dict, bias0: float) -> nn.Module:
    if family.startswith("mlp_"):
        return MLP(n_in, cfg, base_family(family)[4:], bias0)
    if base_family(family) == "rnn":
        return RNN(n_in, cfg, bias0)
    if base_family(family) == "transformer":
        return Transformer(n_in, cfg, bias0)
    raise ValueError(family)


# --------------------------------------------------------------------------- data access

class Inputs:
    """Standardised features, served either as single rows or as the last L seconds per row."""

    def __init__(self, F: np.ndarray, mu: np.ndarray, sd: np.ndarray, seq_len: int | None):
        self.Z = torch.from_numpy(np.clip((F - mu) / sd, -CLIP_SD, CLIP_SD).astype(np.float32)).to(DEVICE)
        self.back = None if seq_len is None else torch.arange(seq_len - 1, -1, -1, device=DEVICE)

    def __call__(self, pos: torch.Tensor) -> torch.Tensor:
        if self.back is None:
            return self.Z[pos]
        return self.Z[pos[:, None] - self.back[None, :]]      # (batch, seq_len, features), oldest first


def sequence_ok(t: np.ndarray, seq_len: int) -> np.ndarray:
    """Row i can be used if rows i-L+1 .. i exist and are consecutive seconds."""
    ok = np.zeros(len(t), bool)
    if len(t) >= seq_len:
        ok[seq_len - 1:] = (t[seq_len - 1:] - t[: len(t) - seq_len + 1]) == seq_len - 1
    return ok


# --------------------------------------------------------------------------- training

def train_and_predict(family, cfg, F, y, t, rows_tr, rows_te, horizon, seed, return_predictor=False):
    """rows_* are positions into F (all development rows, time-ordered) that have a target.
    With return_predictor, also returns f(F_new) -> predictions at rows_te computed from a
    modified copy of F (used for permutation importance)."""
    n_val = int(len(rows_tr) * VAL_SHARE)
    val = rows_tr[-n_val:]
    fit = rows_tr[: len(rows_tr) - n_val]
    fit = fit[t[fit] + horizon < t[val[0]]]

    mu, sd = F[fit].mean(0), F[fit].std(0)
    sd[sd == 0] = 1.0
    inputs = Inputs(F, mu, sd, cfg.get("seq_len"))
    yt = torch.from_numpy(y.astype(np.float32)).to(DEVICE)

    torch.manual_seed(seed)
    g = torch.Generator().manual_seed(seed)
    model = make_model(family, F.shape[1], cfg, float(y[fit].mean())).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=WEIGHT_DECAY)
    lossf = nn.MSELoss()
    fit_t, val_t = torch.from_numpy(fit).to(DEVICE), torch.from_numpy(val).to(DEVICE)

    def predict(pos_t):
        model.eval()
        with torch.no_grad():
            return torch.cat([model(inputs(p)) for p in pos_t.split(4096)])

    best, best_state, bad, epochs = np.inf, None, 0, 0
    for epoch in range(MAX_EPOCHS):
        model.train()
        for b in fit_t[torch.randperm(len(fit_t), generator=g).to(DEVICE)].split(BATCH):
            opt.zero_grad()
            loss = lossf(model(inputs(b)), yt[b])
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
        v = float(lossf(predict(val_t), yt[val_t]))
        epochs = epoch + 1
        if v < best - 1e-6:
            best, bad = v, 0
            best_state = {k: p.detach().clone() for k, p in model.state_dict().items()}
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    model.load_state_dict(best_state)
    rows_te_t = torch.from_numpy(rows_te).to(DEVICE)
    pred = predict(rows_te_t).cpu().numpy().astype(np.float64)
    if not return_predictor:
        return pred, {"epochs": epochs, "val_mse": best}

    def predictor(F_new):
        other = Inputs(F_new, mu, sd, cfg.get("seq_len"))
        model.eval()
        with torch.no_grad():
            return torch.cat([model(other(p)) for p in rows_te_t.split(4096)]).cpu().numpy().astype(np.float64)
    return pred, {"epochs": epochs, "val_mse": best}, predictor


def evaluate(df: pd.DataFrame, family: str, horizon: int, cfgs: list[dict], log=print) -> dict:
    d = df.sort_values("t").reset_index(drop=True)
    feats = family_features(family)
    F = d[feats].to_numpy(np.float64)
    y = d[f"y{horizon}"].to_numpy(np.float64)
    scale = vol_scale(d) if family.endswith("_vs") else np.ones(len(d))   # DECISIONS 8
    t = d["t"].to_numpy()

    # The folds are cut on the rows every family can use, so all families are scored on
    # identical test rows: rows with a target and, for the longest sequence, a full history.
    usable = ~np.isnan(y) & sequence_ok(t, MAX_SEQ_S)
    rows = np.flatnonzero(usable)
    folds = [(rows[tr], rows[te]) for tr, te in walk_forward(t[rows], horizon)]

    grid = []
    for i, cfg in enumerate(cfgs):
        tic = time.time()
        fold_scores, fit_info = [], []
        for k, (tr, te) in enumerate(folds, 1):
            pred, info = train_and_predict(family, cfg, F, y / scale, t, tr, te, horizon, seed=1000 * i + k)
            fold_scores.append(score(y[te], pred * scale[te]))
            fit_info.append(info)
        mean_r2 = float(np.mean([f["r2_zero"] for f in fold_scores]))
        grid.append({"params": cfg, "folds": fold_scores, "fit": fit_info, "mean_r2_zero": mean_r2})
        log(f"  setting {i + 1:>2}/{len(cfgs)} {cfg}  mean R2_zero {100 * mean_r2:6.2f}%  ({time.time() - tic:.0f} s)")
    best = max(range(len(grid)), key=lambda j: grid[j]["mean_r2_zero"])
    fold_info = [{"fold": k, "train_rows": int(len(tr)), "test_rows": int(len(te)),
                  "test_from_utc": str(pd.Timestamp(t[te[0]], unit="s")),
                  "test_to_utc": str(pd.Timestamp(t[te[-1]], unit="s"))}
                 for k, (tr, te) in enumerate(folds, 1)]
    return {"model": f"deep_{family}", "horizon": horizon, "features": feats,
            "folds": fold_info, "grid": grid, "chosen": best}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--family", action="append", help="repeatable; default: all")
    ap.add_argument("--features", default="data/features")
    ap.add_argument("--out", default="reports/results")
    ap.add_argument("--horizons", default=",".join(map(str, HORIZONS)))
    ap.add_argument("--quick", action="store_true", help="2 settings only (smoke test)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--threads", type=int, default=os.cpu_count())
    args = ap.parse_args(argv)
    if args.list:
        for f, g in GRIDS.items():
            print(f, g)
        return
    torch.set_num_threads(args.threads)
    from .ridge import summary_line

    df = load_dev(args.features)
    if any(f.endswith(("_regime", "_vs")) for f in (args.family or [])):
        from .regime import add_regime_columns
        df = add_regime_columns(df)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    print(f"device: {DEVICE}")
    for family in args.family or list(GRIDS):
        cfgs = settings(family)[:2] if args.quick else settings(family)
        for h in map(int, args.horizons.split(",")):
            print(f"\n--- {family}, {h} s horizon ---")
            res = evaluate(df, family, h, cfgs)
            (out / f"deep_{family}_y{h}{'_quick' if args.quick else ''}.json").write_text(json.dumps(res, indent=1))
            print(summary_line(family, res))
    print(f"\nwritten to {out}/")


if __name__ == "__main__":
    main()
