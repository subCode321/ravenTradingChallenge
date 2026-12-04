"""The 2x2 test from DECISIONS.md, entry 1: ridge vs network, base vs base + hand-made terms.

    python -m research.compare                 # reads reports/results/*.json

Uses each model's chosen setting (best mean R^2 against zero across the 5 folds) and compares
models fold by fold, since all four were scored on exactly the same test rows. "Within noise"
means the mean difference across folds is smaller than its standard error (sd / sqrt(5)),
as written in DECISIONS.md. Prints the table and the falsification checks; writes
reports/comparison.md.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .split import HORIZONS

MODELS = {"a": "ridge_a", "b": "ridge_b", "c": "nn_c", "d": "nn_d"}
REFS = {"e": "ref_e", "f": "ref_f"}                    # DECISIONS 5, optional
LABEL = {"a": "(a) ridge, base", "b": "(b) ridge, base + hand-made",
         "c": "(c) network, base", "d": "(d) network, base + hand-made",
         "e": "(e) queue imbalance, line", "f": "(f) queue imbalance, curve"}


def chosen_folds(res: dict, key: str = "r2_zero") -> np.ndarray:
    return np.array([f[key] for f in res["grid"][res["chosen"]]["folds"]])


def diff(r: dict, x: str, y: str) -> dict:
    d = (chosen_folds(r[x]) - chosen_folds(r[y])) * 100       # percentage points of R^2
    se = d.std(ddof=1) / np.sqrt(len(d))
    return {"folds": d, "wins": int((d > 0).sum()), "mean": float(d.mean()), "se": float(se),
            "noise": bool(abs(d.mean()) < se)}


def fmt_diff(name: str, s: dict) -> str:
    per = " ".join(f"{v:+.2f}" for v in s["folds"])
    tag = "within noise" if s["noise"] else ("better" if s["mean"] > 0 else "worse")
    return f"| {name} | {per} | {s['wins']}/5 | {s['mean']:+.2f} ± {s['se']:.2f} | {tag} |"


def run(results_dir: Path) -> str:
    lines = ["# Ridge vs neural network: development folds", "",
             "R² against zero, in %, on the 5 purged walk-forward folds (development data only;",
             "the holdout is untouched). Each model uses the setting with the best mean across folds.", ""]
    gains = {}
    verdicts = []
    for h in HORIZONS:
        try:
            r = {k: json.loads((results_dir / f"{m}_y{h}.json").read_text()) for k, m in MODELS.items()}
        except FileNotFoundError as e:
            lines.append(f"_{h} s: missing {e.filename}_\n")
            continue
        for k, m in REFS.items():
            if (results_dir / f"{m}_y{h}.json").exists():
                r[k] = json.loads((results_dir / f"{m}_y{h}.json").read_text())
        lines += [f"## {h} s horizon", "",
                  "| Model | Fold 1 | Fold 2 | Fold 3 | Fold 4 | Fold 5 | Mean | IC | Dir. acc. >1 bp |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for k in r:
            f = chosen_folds(r[k]) * 100
            ic = chosen_folds(r[k], "ic").mean()
            da = chosen_folds(r[k], "dir_acc_1bp").mean()
            lines.append(f"| {LABEL[k]} | " + " | ".join(f"{v:.2f}" for v in f)
                         + f" | **{f.mean():.2f}** | {ic:.3f} | {da:.3f} |")
        lines += ["", "Differences in R² (percentage points), fold by fold:", "",
                  "| Comparison | Per fold | Wins | Mean ± s.e. | |", "|---|---|---|---|---|"]
        pairs = [("c", "a"), ("d", "b"), ("c", "b"), ("d", "a"), ("b", "a")]
        pairs += [p for p in (("c", "f"), ("d", "f"), ("f", "e")) if p[1] in r and p[0] in r]
        s = {p: diff(r, *p) for p in pairs}
        for (x, y), v in s.items():
            lines.append(fmt_diff(f"{x} − {y}", v))
        lines.append("")
        gains[h] = s
        lines += ["Chosen settings: " + "; ".join(
            f"{k}: {r[k]['grid'][r[k]['chosen']]['params']}" for k in r), ""]

    if 5 in gains:
        g = gains[5][("c", "a")]
        wrong = g["wins"] < 4 or g["mean"] <= 0
        verdicts.append(f"- **5 s, network (c) vs ridge (a):** wins {g['wins']}/5, mean {g['mean']:+.2f} pp. "
                        + ("Hypothesis **rejected** at 5 s." if wrong else "Hypothesis **survives** at 5 s."))
    if 5 in gains and 30 in gains:
        g30, g5 = gains[30][("c", "a")], gains[5][("c", "a")]
        wrong = g30["wins"] >= 4 and g30["mean"] > g5["mean"]
        verdicts.append(f"- **30 s, network (c) vs ridge (a):** wins {g30['wins']}/5, mean {g30['mean']:+.2f} pp. "
                        + ("The network does better at 30 s than at 5 s: hypothesis **rejected** at 30 s."
                           if wrong else "Not a convincing 30 s win: consistent with the hypothesis."))
    for h, s in gains.items():
        cb, db = s[("c", "b")], s[("d", "b")]
        verdicts.append(f"- **{h} s, beyond hand engineering:** (c) − (b) {cb['mean']:+.2f} ± {cb['se']:.2f} pp"
                        + (" (within noise: the network's edge is the two effects already built by hand)" if cb["noise"] else "")
                        + f"; (d) − (b) {db['mean']:+.2f} ± {db['se']:.2f} pp, wins {db['wins']}/5"
                        + (" (the best network does not beat the best ridge)" if db["mean"] <= 0 or db["noise"] else "") + ".")
    lines += ["## Checks written in DECISIONS.md before modelling", ""] + verdicts + [""]
    lines += exploratory(results_dir)
    return "\n".join(lines)


def exploratory(results_dir: Path) -> list[str]:
    """DECISIONS 3: each extra family against network (d). Counts as beating it only with
    at least 4 of 5 fold wins and a mean gain larger than its standard error."""
    out = []
    for h in HORIZONS:
        files = sorted(results_dir.glob(f"deep_*_y{h}.json"))
        ref_path = results_dir / f"nn_d_y{h}.json"
        if not files or not ref_path.exists():
            continue
        ref = json.loads(ref_path.read_text())
        f_path = results_dir / f"ref_f_y{h}.json"
        ref_f = json.loads(f_path.read_text()) if f_path.exists() else None
        out += [f"## Exploratory families vs network (d) and the one-input curve (f), {h} s (DECISIONS 3, 5)", "",
                "| Family | Chosen setting | Per fold (R² %) | Mean | vs (d): wins | Mean gain ± s.e. | Beats (d)? "
                "| vs (f): wins | Mean gain ± s.e. | Beats (f)? |",
                "|---|---|---|---|---|---|---|---|---|---|"]
        rows = []
        for f in files:
            r = json.loads(f.read_text())
            s = diff({"x": r, "y": ref}, "x", "y")
            per = chosen_folds(r) * 100
            ok = s["wins"] >= 4 and s["mean"] > s["se"]
            row = (f"| {f.stem[5:-len(f'_y{h}')]} | {r['grid'][r['chosen']]['params']} | "
                   + " ".join(f"{v:.2f}" for v in per) + f" | **{per.mean():.2f}** | {s['wins']}/5 | "
                   + f"{s['mean']:+.2f} ± {s['se']:.2f} | {'yes' if ok else 'no'} |")
            if ref_f is not None:
                sf = diff({"x": r, "y": ref_f}, "x", "y")
                okf = sf["wins"] >= 4 and sf["mean"] > sf["se"]
                row += f" {sf['wins']}/5 | {sf['mean']:+.2f} ± {sf['se']:.2f} | {'yes' if okf else 'no'} |"
            else:
                row += " | | |"
            rows.append((per.mean(), row))
        out += [r for _, r in sorted(rows, reverse=True)]
        d_mean = chosen_folds(ref).mean() * 100
        out += ["", f"Network (d) for reference: mean {d_mean:.2f}%.", ""]
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default="reports/results")
    ap.add_argument("--out", default="reports/comparison.md")
    args = ap.parse_args(argv)
    text = run(Path(args.results))
    Path(args.out).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
