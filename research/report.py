"""Tables and charts for the narrative notebook. Reads only the saved results in reports/,
so the notebook runs without the raw capture.

    from research import report
    R = report.load_results("reports/results")
    report.summary_table(R, 5)
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

LABEL = {
    "ridge_a": "(a) ridge, base", "ridge_b": "(b) ridge, base + hand-made",
    "nn_c": "(c) network, base", "nn_d": "(d) network, base + hand-made",
    "ref_e": "(e) queue imbalance, line", "ref_f": "(f) queue imbalance, cubic",
    "deep_mlp_tanh": "MLP tanh", "deep_mlp_relu": "MLP ReLU", "deep_mlp_leaky_relu": "MLP leaky ReLU",
    "deep_mlp_gelu": "MLP GELU", "deep_mlp_elu": "MLP ELU", "deep_mlp_silu": "MLP SiLU",
    "deep_mlp_tanh_regime": "MLP tanh + regime", "deep_rnn": "GRU/LSTM", "deep_transformer": "Transformer",
    "deep_rnn_raw": "GRU/LSTM, raw returns", "deep_transformer_raw": "Transformer, raw returns",
    "deep_transformer_mh": "Transformer, multi-horizon decoder", "deep_fine": "C: 100 ms model",
    "avg_f_tanh_transformer": "B: avg of (f), tanh, Transformer",
    "avg2_f_tanh_transformer_fine": "B2: B + 100 ms model",
}
PRE_REGISTERED = ["ridge_a", "ridge_b", "nn_c", "nn_d"]
REFERENCE = ["ref_e", "ref_f"]


def load_results(results_dir: str | Path) -> dict[str, dict[int, dict]]:
    """{model: {horizon: result json}} for every model in LABEL that has a result file."""
    out: dict[str, dict[int, dict]] = {}
    for m in LABEL:
        for h in (5, 30):
            f = Path(results_dir) / f"{m}_y{h}.json"
            if f.exists():
                out.setdefault(m, {})[h] = json.loads(f.read_text())
    return out


def fold_r2(res: dict) -> np.ndarray:
    """R² against zero (%) of the chosen setting, one value per fold."""
    g = res["grid"][int(res["chosen"])]
    return 100 * np.array([f["r2_zero"] for f in g["folds"]])


def fold_metric(res: dict, key: str) -> np.ndarray:
    g = res["grid"][int(res["chosen"])]
    return np.array([f[key] for f in g["folds"]])


def summary_table(R: dict, h: int, against: str = "ridge_b") -> pd.DataFrame:
    """One row per model: mean fold R² (± s.e.), IC, direction accuracy, folds won against `against`."""
    rows = []
    base = fold_r2(R[against][h]) if against in R and h in R[against] else None
    for m, by_h in R.items():
        if h not in by_h:
            continue
        r = fold_r2(by_h[h])
        row = {"model": LABEL[m], "mean R² %": r.mean(), "s.e.": r.std(ddof=1) / np.sqrt(len(r)),
               "IC": fold_metric(by_h[h], "ic").mean(), "dir. acc. >1 bp": fold_metric(by_h[h], "dir_acc_1bp").mean()}
        if base is not None and m != against:
            d = r - base
            row[f"folds beating {against[-1]}"] = f"{int((d > 0).sum())}/{len(d)}"
            row[f"gain vs {against[-1]} (pp)"] = f"{d.mean():+.2f} ± {d.std(ddof=1) / np.sqrt(len(d)):.2f}"
        rows.append(row)
    return pd.DataFrame(rows).sort_values("mean R² %", ascending=False).reset_index(drop=True)


def plot_gain(R: dict, h: int, ax, against: str = "ridge_b"):
    """Paired gain over `against`, fold by fold: mean ± s.e. of the 5 differences. Pairing removes
    the fold-to-fold swings that every model shares (fold 1 is easy for all of them)."""
    base = fold_r2(R[against][h])
    rows = []
    for m, by_h in R.items():
        if m == against or h not in by_h:
            continue
        d = fold_r2(by_h[h]) - base
        rows.append((LABEL[m], d.mean(), d.std(ddof=1) / np.sqrt(len(d)), int((d > 0).sum()), m))
    rows.sort(key=lambda r: r[1])
    colors = ["#2a6fdb" if r[4] in PRE_REGISTERED else "#8a8a8a" if r[4] in REFERENCE else "#d9822b" for r in rows]
    ax.barh([r[0] for r in rows], [r[1] for r in rows], xerr=[r[2] for r in rows], color=colors, height=0.6,
            error_kw={"lw": 1})
    for i, r in enumerate(rows):
        ax.text(max(r[1] + r[2], 0) + 0.02, i, f"{r[3]}/5", va="center", fontsize=7)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel(f"Gain in R² over {LABEL[against]} (percentage points), mean ± 1 s.e. over 5 folds")
    ax.set_title(f"{h} s horizon, development folds: gain over ridge (text = folds won)")
    ax.grid(axis="x", alpha=0.3)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color="#2a6fdb", label="pre-registered (a), (c), (d)"),
                       Patch(color="#8a8a8a", label="one-input reference (e), (f)"),
                       Patch(color="#d9822b", label="exploratory")],
              loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, fontsize=8, frameon=False)


def plot_timeline(ax):
    """Capture, the 5 expanding walk-forward folds on development, and the holdout."""
    from .split import CAPTURE_END_S, CAPTURE_START_S, HOLDOUT_START_S, N_FOLDS
    hrs = lambda s: (s - CAPTURE_START_S) / 3600
    edges = np.linspace(0, hrs(HOLDOUT_START_S), N_FOLDS + 2)     # equal-count blocks, roughly equal time
    for k in range(1, N_FOLDS + 1):
        ax.barh(k, edges[k] - edges[0], left=edges[0], color="#2a6fdb", height=0.6, label="train" if k == 1 else None)
        ax.barh(k, edges[k + 1] - edges[k], left=edges[k], color="#d9822b", height=0.6, label="test" if k == 1 else None)
    ax.barh(N_FOLDS + 1.2, hrs(CAPTURE_END_S) - hrs(HOLDOUT_START_S), left=hrs(HOLDOUT_START_S), color="#555",
            height=0.6, label="holdout (scored once, at the end)")
    ax.set_yticks(list(range(1, N_FOLDS + 1)) + [N_FOLDS + 1.2])
    ax.set_yticklabels([f"fold {k}" for k in range(1, N_FOLDS + 1)] + ["holdout"])
    ax.invert_yaxis()
    ax.set_xlabel("Hours since the capture started (2 Dec 2026, 16:55 UTC)")
    ax.set_title("Walk-forward validation: train on the past, test on the next block, purge the seconds in between")
    ax.grid(axis="x", alpha=0.3)
    ax.legend(fontsize=8, loc="upper right")


def plot_folds(R: dict, h: int, models: list[str], ax):
    for m in models:
        if m in R and h in R[m]:
            r = fold_r2(R[m][h])
            ax.plot(range(1, len(r) + 1), r, marker="o", lw=2, label=LABEL[m])
    ax.set_xlabel("Walk-forward fold (later folds train on more data)")
    ax.set_ylabel("R² against zero (%)")
    ax.set_xticks(range(1, 6))
    ax.set_title(f"{h} s horizon: fold by fold")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)


def plot_imbalance_curve(R: dict, ax, h: int = 5):
    """The fitted (e) line and (f) cubic in queue imbalance, one curve per fold."""
    q = np.linspace(-1, 1, 201)
    for m, style in (("ref_f", "-"), ("ref_e", "--")):
        if m not in R or h not in R[m]:
            continue
        for k, f in enumerate(R[m][h]["folds"]):
            c = np.asarray(f["coef"])
            ax.plot(q, sum(c[i] * q ** i for i in range(len(c))), style, color="#d9822b" if m == "ref_f" else "#555",
                    alpha=0.35 + 0.13 * k, lw=1.5, label=LABEL[m] if k == len(R[m][h]["folds"]) - 1 else None)
    ax.set_xlabel("Queue imbalance at the touch, (bid qty − ask qty) / (bid qty + ask qty)")
    ax.set_ylabel(f"Predicted {h} s spot mid move (bp)")
    ax.set_title("What the signal looks like: one curve per fold (darker = later)")
    ax.axhline(0, color="black", lw=0.8)
    ax.axvline(0, color="black", lw=0.8)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)


def importance_table(path: str | Path, h: int = 5, top: int = 8) -> pd.DataFrame:
    imp = json.loads(Path(path).read_text())[str(h)]
    rows = {}
    for m, d in imp.items():
        for k, v in d.items():
            if k != "_base":
                rows.setdefault(k, {})[LABEL.get(m, m)] = v["mean"]
    t = pd.DataFrame(rows).T
    return t.reindex(t.abs().max(axis=1).sort_values(ascending=False).index).head(top)


def plot_importance(path: str | Path, ax, h: int = 5, top: int = 8):
    t = importance_table(path, h, top).iloc[::-1]
    y = np.arange(len(t))
    w = 0.8 / len(t.columns)
    for i, c in enumerate(t.columns):
        ax.barh(y + i * w, t[c], height=w, label=c)
    ax.set_yticks(y + 0.4 - w / 2)
    ax.set_yticklabels(t.index)
    ax.set_xlabel("Drop in R² when the input is shuffled (percentage points)")
    ax.set_title(f"{h} s horizon: which inputs the models use")
    ax.axvline(0, color="black", lw=0.8)
    ax.grid(axis="x", alpha=0.3)
    ax.legend(fontsize=8)


def holdout_table(path: str | Path, h: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    r = json.loads(Path(path).read_text())[str(h)]
    models = pd.DataFrame([{"model": LABEL.get(m, m), "R² %": 100 * s["r2_zero"], "IC": s["ic"],
                            "dir. acc. >1 bp": s["dir_acc_1bp"], "RMSE bp": s["rmse"]} for m, s in r["models"].items()])
    pairs = pd.DataFrame([{"comparison": " − ".join(LABEL.get(x, x).split(" ")[0] for x in k.split("-")),
                           "difference (pp)": v["diff_pp"], "90% low": v["lo"], "90% high": v["hi"]}
                          for k, v in r["pairs"].items()])
    return models, pairs


def plot_holdout_pairs(path: str | Path, ax, h: int = 5):
    r = json.loads(Path(path).read_text())[str(h)]["pairs"]
    names = [" − ".join(LABEL.get(x, x) for x in k.split("-")) for k in r]
    pt = np.array([v["diff_pp"] for v in r.values()])
    lo = np.array([v["lo"] for v in r.values()])
    hi = np.array([v["hi"] for v in r.values()])
    y = np.arange(len(names))[::-1]
    ax.errorbar(pt, y, xerr=[pt - lo, hi - pt], fmt="o", color="#2a6fdb", capsize=4)
    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=8)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("Difference in holdout R² (percentage points), 90% block-bootstrap interval")
    ax.set_title(f"{h} s horizon, holdout: is the difference real?")
    ax.grid(axis="x", alpha=0.3)


def cost_curve(y: np.ndarray, pred: np.ndarray, t: np.ndarray, h: int,
               costs=np.linspace(0, 6, 61), thresholds=(0.0, 0.5, 1.0, 2.0)) -> pd.DataFrame:
    """Break-even curve for a deliberately simple strategy (brief §5.3).

    Assumptions: decisions every h seconds on non-overlapping windows; position = sign(pred)
    (one unit) when |pred| > threshold, else flat; gross = position × the realised spot mid
    move over the next h s (bp); every trade pays a round-trip cost c (bp). Mid-to-mid, no
    latency, no queue position, no market impact: an upper bound, not a backtest.
    """
    keep = (t - t.min()) % h == 0
    y, pred = y[keep], pred[keep]
    rows = []
    for th in thresholds:
        pos = np.where(np.abs(pred) > th, np.sign(pred), 0.0)
        n = int((pos != 0).sum())
        gross = float((pos * y).sum() / max(n, 1))
        for c in costs:
            rows.append({"threshold_bp": th, "cost_bp": float(c), "trades": n,
                         "gross_bp_per_trade": gross, "net_bp_per_trade": gross - c})
    return pd.DataFrame(rows)


def plot_cost_curve(cc: pd.DataFrame, ax, title: str):
    for th, g in cc[cc.trades > 0].groupby("threshold_bp"):
        ax.plot(g.cost_bp, g.net_bp_per_trade, lw=2,
                label=f"trade if |forecast| > {th:g} bp ({int(g.trades.iloc[0]):,} trades, "
                      f"break-even {g.gross_bp_per_trade.iloc[0]:.2f} bp)")
    ax.axhline(0, color="black", lw=0.8)
    ax.axvline(5, color="red", lw=1, ls=":")
    ax.text(4.95, ax.get_ylim()[1] * 0.85, "retail taker fee ≈ 5 bp ", color="red", fontsize=8, ha="right")
    ax.set_xlabel("Assumed round-trip cost (bp)")
    ax.set_ylabel("Net P&L per trade (bp)")
    ax.set_title(title)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
