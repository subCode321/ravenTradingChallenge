## 10. Freeze: what the holdout will score (7 Dec 2026, deadline day, before the holdout is read)

**The full-data development run.** On the deadline day the folds were re-run on the full
development data (2 Dec 18:02 to 5 Dec 19:00 UTC, 261,775 rows; 5 folds of ~43,600 test rows)
for ridge (a)/(b), the references (e)/(f), the networks (c)/(d) and the Transformer. These
replace the earlier runs on the first ~25 h (kept in `reports/results_preview/`). The tanh
networks did not finish in time and keep the settings chosen on the earlier folds.

5 s, R² against zero (%), per fold and mean:

| Model | Folds 1–5 | Mean |
|---|---|---|
| (a) ridge, base | −0.30 0.82 0.75 0.28 0.45 | 0.40 |
| (b) ridge, base + hand-made | −0.05 0.98 0.86 0.30 0.49 | 0.52 |
| (c) network, base | 0.22 1.14 0.92 0.25 0.39 | 0.58 |
| (d) network, base + hand-made | 0.36 1.22 0.95 0.22 0.44 | 0.64 |
| (e) queue imbalance, line | 0.59 1.04 0.85 0.20 0.21 | 0.58 |
| (f) queue imbalance, cubic | 0.67 1.04 0.88 0.22 0.23 | 0.61 |
| Transformer | 0.49 1.03 0.87 0.17 0.27 | 0.57 |

**This changes the development answer.** On the first ~25 h, (d) beat (b) in 5/5 folds
(+0.67 ± 0.30 pp). On the full data it wins 3/5 (+0.12 ± 0.09), which fails the rule of entry 3
(at least 4/5 and a mean gain above its s.e.). The networks' edge came mostly from the earliest,
most predictable hours. (d) − (f) is +0.03 ± 0.09 (3/5) and the Transformer is below (f) in 4/5.
Every level is also lower: about 0.4–0.6% instead of 1–2%. At 30 s nothing exceeds 0.13%
((f) 0.13, (e) 0.12, (b) 0.11; networks 0.04–0.05).

**Decision.** Development work stops here. `python -m research.holdout` scores the models below
once. Each keeps its chosen setting (full-data folds where available, earlier folds for the two
tanh networks) and is re-fitted on all development rows, with its usual early stopping on the last
15% of them. Nothing is changed after scoring; if a bug is found, the fix is reported next to the
first result, not in its place.

| Model | Why it is here |
|---|---|
| (a), (b) ridge; (c), (d) network | pre-registered (entry 1) |
| (e) queue imbalance, line; (f) cubic | one-input references (entry 5) |
| tanh network + regime inputs | best single exploratory network on the earlier folds |
| Transformer | best sequence model on the earlier folds |
| B: average of (f), tanh network, Transformer | best on the earlier folds; fixed equal weights |

**Primary result.** 5 s horizon: (d) − (b), does the network beat ridge on the same features?
Secondary: (d) − (f) and B − (f), do the networks add anything beyond the curved imbalance effect?
30 s is reported but is not the main question.

**What counts as a "yes".** A difference above zero whose 90% block-bootstrap interval (30-minute
blocks) excludes zero. One holdout of 18.5 hours is a single period, so an interval that touches
zero is reported as "not shown", not as "no". Given the full-data folds above, I expect "not shown"
for (d) − (b) and (d) − (f).

**Left out, and why.** Other activations, GRU/LSTM, raw-return inputs, the multi-horizon decoder,
volatility-scaled targets and the 100 ms model (C) all scored at or below the models above on the
earlier folds; scoring them too would only add chances of a lucky holdout result. B2 equalled B.
