"""Write notebooks/report.ipynb, the narrative notebook. All logic lives in research/report.py;
the notebook only tells the story and calls it. It reads saved results from reports/, so it runs
without the raw capture.

    python scripts/make_report_notebook.py
    jupyter nbconvert --to notebook --execute --inplace notebooks/report.ipynb
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.strip("\n").splitlines(True)}


cells = [
    md("""
# Can a small neural network beat ridge at forecasting BTC's next 5 seconds?

*Soubhagya Sekhar Mohapatra — Raven Trading BTC short-horizon challenge, December 2026*

**Short answer.** No. On the holdout, scored once, every model explains about 1.1% of the 5 s variance, and the network (d) came out 0.06 pp *below* ridge (b) on the same features (90% interval −0.14 to −0.00). Nearly all of the signal is the current queue imbalance at the touch, which a one-input cubic captures as well as any network. At 30 s nothing beats a zero forecast.

This notebook is the argument; the code is in `research/` and every choice is logged, with its
date, in `DECISIONS.md` before the result it led to.
"""),
    code("""
import json, sys
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
sys.path.insert(0, '..')
from research import report as rp

RESULTS, REPORTS = Path('../reports/results'), Path('../reports')
R = rp.load_results(RESULTS)
pd.set_option('display.precision', 3)
plt.rcParams.update({'figure.dpi': 110, 'font.size': 9})
print(f'{len(R)} models with saved results')
"""),
    md("""
## 1. The question

The target is the move in Binance BTCUSDT **spot** mid-price over the next 5 s and 30 s, in basis
points, forecast once a second from data received *before* that second. The research question
(brief §11, idea 11) is whether a small feed-forward network beats ridge regression **on the same
features**, which separates two things a network could add: a better shape for effects ridge
already sees (curvature, interactions), or nothing that regularised linear regression doesn't.

My hypothesis, written before modelling (DECISIONS 1): the link between queue imbalance at the
touch and the next move is curved and depends on how busy the market is, so a network should beat
ridge, and should beat it by more when given hand-made terms for those shapes.

Four pre-registered models answer it: ridge on 18 base features (a), ridge with 2 hand-made terms
(b), and a network on each set, (c) and (d). Each gets the same tuning budget: 20 settings,
chosen by mean R² over the folds.
"""),
    md("""
## 2. The data

Data quality is good: the required streams cover 99.87–99.90% of all seconds; the only real gaps are a planned 39 s restart and a 4½-minute laptop sleep on 3 Dec; every missing trade id falls in those gaps and matches Binance's archive id for id; no crossed quotes; our own order book matches Binance's depth10 in 99.95% (spot) and 100% (perp) of comparable snapshots. The laptop clock drifted until the time service was fixed on 3 Dec; since every stream uses the same clock, that cannot leak.

The capture ran from 2 Dec 16:55 UTC to 6 Dec 13:30 UTC (about 92.6 hours) on a Windows laptop,
with three collector processes: the required streams, our own local order book, and extras. The
data-quality report is in `reports/data_quality.md` and the id-by-id check against Binance's own
trade archive in `reports/archive_check.md`.
"""),
    code("""
for name in ['archive_check.md']:
    p = REPORTS / name
    if p.exists():
        text = p.read_text(encoding='utf-8')
        print(text[text.index('| venue'):text.index('When we were blind')].strip())
"""),
    md("""
## 3. Validation

Rows are 1-second steps; features use only messages with `ts_local < t`. Development data is cut
into 6 equal blocks: 5 expanding folds train on the past and test on the next block, with the last
seconds before each test block purged so no training label overlaps it. The last 20% of the
capture is a separate holdout file, which the code refuses to load until DECISIONS.md has a
"Freeze" entry; it was scored once, at the end.
"""),
    code("""
fig, ax = plt.subplots(figsize=(9, 3.2))
rp.plot_timeline(ax)
fig.tight_layout()
"""),
    md("""
## 4. Results on the development folds

The folds below are on the full development data (to 5 Dec 19:00 UTC), except the two tanh networks, which kept settings chosen on the first ~25 h. On that first day the networks beat ridge in every fold (+0.67 pp, `reports/comparison_preview.md`); on the full data the gain is +0.12 ± 0.09 pp in 3/5 folds, which fails the rule fixed in advance (≥ 4/5 and gain > s.e.). Fold 1 is where the network gains were: the earliest, most predictable hours.
"""),
    code("""
fig, ax = plt.subplots(figsize=(8, 4))
rp.plot_folds(R, 5, ['ridge_b', 'nn_d', 'ref_f', 'avg_f_tanh_transformer'], ax)
fig.tight_layout()
"""),
    code("""
fig, ax = plt.subplots(figsize=(9, 7.5))
rp.plot_gain(R, 5, ax)
fig.tight_layout()
"""),
    code("rp.summary_table(R, 5)"),
    code("rp.summary_table(R, 30)"),
    md("""
## 5. What the networks learned

The fitted curves of (e) and (f) show the whole story: a positive imbalance (more size on the bid) predicts an up-move of up to about 1 bp over 5 s, with a mild S-shape. Permutation importance (first ~25 h) agrees: shuffling the imbalance inputs removes more than each model's whole score, and nothing else matters by more than ~0.2 pp. The networks learn this curve; they do not find anything else.
"""),
    code("""
fig, ax = plt.subplots(figsize=(8, 4.5))
rp.plot_imbalance_curve(R, ax)
fig.tight_layout()
"""),
    code("""
if (REPORTS / 'importance.json').exists():
    fig, ax = plt.subplots(figsize=(8, 4.5))
    rp.plot_importance(REPORTS / 'importance.json', ax)
    fig.tight_layout()
"""),
    md("""
## 6. What didn't work

Eight exploratory families, each logged before it was run (DECISIONS 3–9): six activations, GRU/LSTM, an encoder Transformer and a multi-horizon decoder, raw-return inputs, regime inputs, volatility-scaled targets, and a 100 ms view of the last two seconds. None beat the one-input curve (f) by the fixed rule. Volatility scaling made every model worse; regime inputs broke when the regime moved out of the training range.
"""),
    md("""
## 7. The holdout, scored once

Nine models, frozen in DECISIONS 10, each re-fitted on all development rows and scored once. The primary comparison (d) − (b) is −0.06 pp, interval −0.14 to −0.00: ridge was, if anything, slightly better. (d) − (f) is not shown (−0.07 to +0.15). Only the fixed average B edges out (f), by +0.09 pp (+0.03 to +0.16) — a small, real but economically tiny gain. At 30 s all models are at or below zero.
"""),
    code("""
if (REPORTS / 'holdout.json').exists():
    for h in (5, 30):
        models, pairs = rp.holdout_table(REPORTS / 'holdout.json', h)
        print(f'--- {h} s ---'); display(models); display(pairs)
    fig, ax = plt.subplots(figsize=(8, 4))
    rp.plot_holdout_pairs(REPORTS / 'holdout.json', ax)
    fig.tight_layout()
"""),
    md("""
## 8. Would it pay? (brief §5.3)

A deliberately simple strategy on the holdout: every 5 s, go one unit long or short in the
direction of the forecast if it is larger than a threshold, close after 5 s, and pay a round-trip
cost *c*. Mid-to-mid fills, no latency and no queue position, so this is an upper bound.

The forecasts are worth well under the ~5 bp a retail taker pays per side: whatever value exists belongs to someone posting passive orders, not crossing the spread.
"""),
    code("""
import numpy as np
f = REPORTS / 'holdout_preds_y5.npz'
if f.exists():
    z = np.load(f)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4), sharey=True)
    for ax, m in zip(axes, ['nn_d', 'avg_f_tanh_transformer']):
        rp.plot_cost_curve(rp.cost_curve(z['y'], z[m], z['t'], 5), ax, f'Holdout, 5 s: {rp.LABEL[m]}')
    fig.tight_layout()
"""),
    md("""
## 9. My read

The honest result is a well-measured null. A small network does not beat ridge here, because there is little structure beyond one curved effect of queue imbalance, and that effect is easy for ridge-with-a-cubic-term to capture. The first day of data suggested otherwise; more data and the holdout did not. The most useful next steps are a longer capture spanning more regimes, and features that describe the queue itself (depletion, size relative to trades) rather than bigger models on the same inputs.
"""),
]

nb = {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"}},
      "nbformat": 4, "nbformat_minor": 5}
out = ROOT / "notebooks" / "report.ipynb"
out.write_text(json.dumps(nb, indent=1), encoding="utf-8")
print(f"wrote {out}")
