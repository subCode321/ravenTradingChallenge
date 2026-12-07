## 10. Freeze: what the holdout will score (7 Dec 2026, deadline day, before the holdout is read)

**What changed from the plan.** Entry 2 planned to rerun every model on the full development
data (to 5 Dec 19:00 UTC, 261,775 rows) before freezing. The features were rebuilt on it, but on
the deadline day Colab gave no GPU, and the full rerun of 20 settings × 5 folds per family would
take hours on the laptop's CPU. Rather than rush a partial rerun, the choices below rest on the
development folds already run (entries 3–9: data to 3 Dec 18:24 UTC, 86,845 rows, about the
first third of development). That is less development data for choosing than planned, and the
README says so.

**Decision.** Development work stops here. `python -m research.holdout` scores the models below
once. Each keeps the setting chosen on those folds and is re-fitted on **all** development rows
(to 5 Dec 19:00 UTC), with its usual early stopping on the last 15% of them. Nothing is changed
after scoring; if a bug is found, the fix is reported next to the first result, not in its place.

| Model | Why it is here |
|---|---|
| (a), (b) ridge; (c), (d) network | pre-registered (entry 1) |
| (e) queue imbalance, line; (f) cubic | one-input references (entry 5) |
| tanh network + regime inputs | best single exploratory network on development (1.99) |
| Transformer | best sequence model on development (1.92) |
| B: average of (f), tanh network, Transformer | best development score (2.04); fixed weights |

**Primary result.** 5 s horizon, R² against zero: (d) − (b), i.e. does the network beat ridge on
the same features? On development: +0.67 ± 0.30 pp, 5/5 folds. Secondary: (d) − (f) and B − (f),
i.e. do the networks add anything beyond the curved imbalance effect? On development: within
noise (−0.12 ± 0.12) and 3/5 folds (+0.14 ± 0.09). 30 s is reported but is not the main question:
nothing beat the straight line (e) there.

**What counts as a "yes".** A difference above zero whose 90% block-bootstrap interval (30-minute
blocks) excludes zero. One holdout of 18.5 hours is a single period, so an interval that touches
zero is reported as "not shown", not as "no".

**Left out, and why.** Other activations, GRU/LSTM, raw-return inputs, the multi-horizon decoder,
volatility-scaled targets and the 100 ms model (C) all scored at or below the models above on
development; scoring them too would only add chances of a lucky holdout result. B2 equalled B.
