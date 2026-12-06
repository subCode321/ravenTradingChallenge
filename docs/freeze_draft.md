# DRAFT — not active. Paste into DECISIONS.md as entry 10 only after the full-data
# development results are in and you agree with every line. The heading contains the word
# "Freeze", so pasting it unlocks the holdout.

## 10. Freeze: what the holdout will score (date, time IST)

**Decision.** Development work stops here. The holdout (5 Dec 19:00 UTC to 6 Dec 13:30 UTC)
will be scored once by `python -m research.holdout`, with no changes to features, settings or
models afterwards. If a bug is found after scoring, it is fixed and reported next to the first
result, never in its place.

**Models scored** (each with the setting already chosen on the development folds, re-fitted on
all development rows):

| Model | Why it is here |
|---|---|
| (a) ridge, 18 base features | pre-registered |
| (b) ridge, base + 2 hand-made | pre-registered |
| (c) network, base | pre-registered |
| (d) network, base + hand-made | pre-registered — the main question: does (d) beat (b)? |
| (e) queue imbalance, straight line | reference: one input |
| (f) queue imbalance, cubic | reference: the curve the networks seem to learn |
| tanh network + regime inputs | best single exploratory network on development |
| Transformer | best sequence model on development |
| B: average of (f), tanh network, Transformer | best development score overall |

**Primary result.** The 5 s horizon, R² against a zero forecast, for (d) − (b) (does a neural
network beat ridge?), reported with a 90% block-bootstrap interval (30-minute blocks).
Secondary: (d) − (f) and B − (f) (do the networks add anything beyond the curved imbalance
effect?). The 30 s horizon is reported but is not the main question, because on development
nothing beat the straight line (e) there.

**What would count as a "yes".** A difference above zero whose 90% interval excludes zero.
One holdout of about 18 hours is a single test period, so a "yes" with an interval that
touches zero is reported as "not shown", not as "no".

**Not included, and why.** Other activations, RNNs, raw-return inputs, the multi-horizon
decoder, volatility-scaled targets and the 100 ms model (C) all scored at or below the models
above on development, so scoring them on the holdout would only add chances of a lucky result.
B2 gave the same score as B and is left out for the same reason.
