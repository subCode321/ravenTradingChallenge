# Decisions

## 1. Research question and hypothesis (3 Dec 2026, before any modelling)

**Question** (brief §11, idea 11): can a neural network beat ridge regression at
predicting the BTCUSDT spot mid-price move over the next 5 and 30 seconds, trained
on a few days of data?

### What I think is true

- **At 5 s, a neural network will beat ridge out of sample, by a small margin.**
- **At 30 s, it will not:** there is little non-linear structure there to find.

### Why: the market mechanism

On Binance BTCUSDT spot the spread is almost always one tick, so the mid-price moves
when the queue at the best bid or best ask runs out. Queue imbalance should therefore
predict the next few seconds. My exploration suggests the relationship is not a
straight line, in two ways:

1. **It is curved.** The effect is strongest when one side of the queue is nearly
   empty and flat in the middle: an S-shape. Out of sample, a simple curve beat a
   straight line in 18 of 23 hours at 5 s (median gain +0.2 points of R²), but in
   only 9 of 23 at 30 s, which is no better than chance.
2. **Its strength depends on how calm the market is.** The hourly correlation with
   the next 5 s move was 0.20–0.33 in calm hours (typical 5 s move 1–2 bp) and
   0.04–0.18 in busy ones (3.5–10 bp). When the market is calm, emptying queues
   are what move the price; when it is busy, other order flow swamps them.

Ridge gives each input one fixed straight-line weight, so it misses both effects
unless they are engineered in by hand. A neural network can learn both from the data.

### What I mean by "straight line" and "curve"

Both are rules that turn queue imbalance (from −1 to +1) into a predicted move:

- **Straight line:** predicted move = a + b × imbalance. Doubling the imbalance
  always doubles its effect. This is the only shape ridge can draw from a single input.
- **Curve:** predicted move = a + b × imbalance + c × imbalance² + d × imbalance³
  (a cubic). It can bend: nearly flat around zero and steep near ±1, the S-shape I
  saw in the data, where a nearly empty queue matters far more than a mildly uneven one.

The curve is more flexible, so it always fits the data it was fitted on at least as
well. To make the comparison fair, in each hour I fitted both rules on one half and
scored them on the other half, which neither had seen, then swapped the halves and
averaged. A rule that only bends around noise gains nothing on unseen data, so
**"the curve beats the line" means it explained more of the moves in the unseen
half** (higher R² against predicting zero). A neural network is, in effect, a much
more flexible curve-maker that can also combine inputs, so if even a simple curve
can't beat the line, a network has little real shape to find.

### Features (fixed now, before modelling)

Every feature uses only data received up to the prediction time. Moves are in bp.

**Base set**: each has a market story:

| Feature | Definition | Why it might predict |
|---|---|---|
| Queue imbalance | (bid size − ask size) / (bid size + ask size) at the best quote, spot | The thinner side is eaten first |
| Depth imbalance | Same, summed over the top 10 levels, spot | Liquidity just behind the best quote |
| Order-flow imbalance, w = 5 s, 30 s | Net change in best bid/ask size over the last w seconds (Cont et al.), scaled by depth | The stream of changes vs the snapshot |
| Trade flow, w = 5 s, 30 s | Signed spot taker volume / total volume, last w seconds | Aggressive buying or selling pressure |
| Perp move, 1 s | Perp mid move over the last second | Leveraged traders may move first |
| Bybit perp move, 1 s | Bybit perp mid move over the last second | Another venue may move first |
| Perp–spot gap | Perp/spot price gap minus its 5-minute average | A gap tends to close |
| Spot move, w = 5 s, 30 s | Spot mid move over the last w seconds | Short-term momentum or reversal |
| `ts_delta(spot, w)`, w = 10 s, 60 s, 300 s | Spot mid move over the last w seconds | Momentum or reversal at three time scales |
| `ts_zscore(spot, w)`, w = 10 s, 60 s, 300 s | (spot mid − its w-second mean) / its w-second std, std floored at 1 bp | How stretched the price is, at three time scales |
| Volatility, 30 s | Root-sum-square of 1 s spot moves over the last 30 s | How busy the market is |

That is 19 base features.

> **Correction (3 Dec, same day, before modelling):** the table lists 18 base
> features, not 19. The count was a typo; no feature was added or removed.

**Why several windows instead of one:** different traders react on different time
scales, from algorithms in seconds to people over minutes. Rather than pick one window
by testing several on the same data, which would flatter the winner, I give both models
a few windows chosen in advance (5 s and 30 s, matching the two horizons, for order
flow, trade flow and spot moves; 10 s, 60 s and 300 s, spaced evenly on a log scale,
for `ts_delta` and `ts_zscore`) and let validation decide how much each matters.
Some of these overlap (the 30 s spot move sits between `ts_delta` at 10 s and 60 s);
ridge's penalty handles overlapping inputs. A 300 s window needs 5 minutes of history,
so the first 5 minutes after any gap in the data get no prediction.

**Hand-made non-linear terms** (added on top of the base set):

| Feature | Definition | Why |
|---|---|---|
| Curved imbalance | (queue imbalance)³ | The S-shape: strongest at the extremes |
| Imbalance per movement | queue imbalance / (1 + volatility over 30 s) | Queues matter more when the market is calm |

### The test: two feature sets × two models

|  | Base set | Base + hand-made terms |
|---|---|---|
| **Ridge** | (a) | (b) |
| **Neural network** | (c) | (d) |

Same data, same validation folds, and the same tuning budget for each model
(20 settings each: ridge's penalty; the network's size, dropout and learning rate).

### What would convince me I am wrong

Scored on 5 purged walk-forward validation folds before the holdout, using R² against
zero and the information coefficient (brief §5.1). "Within noise" means the mean
difference across folds is smaller than its standard error.

- **At 5 s:** the network (c) fails to beat ridge (a) in at least 4 of 5 folds, or
  its mean gain is zero or negative. Then a few days of data is not enough for a
  network to learn even the structure I found.
- **At 30 s:** the network beats ridge in at least 4 of 5 folds, by more than its
  gain at 5 s. Then there is structure at 30 s that my exploration missed.
- **Does the network add anything beyond my engineering?** If ridge with the
  hand-made terms (b) matches the network (c) within noise, the network's edge is
  only the two effects I already built by hand. If the network on everything (d)
  doesn't beat (b), the best ridge is as good as the best network.

The holdout is evaluated once, at the end, as the final check.

### Evidence this is based on

`python -m research.explore_shapes` on 23 complete hours (2 Dec 17:00 to 3 Dec
15:00 UTC), early in the capture and well before the holdout: for each hour, a
straight line, a curve and a queue-size interaction were fitted on one half and
scored on the other half, with a purge between halves.

## 2. When the capture ends, and where the holdout starts (3 Dec 2026, before any modelling)

**The capture ends 6 Dec 2026, 13:30:00 UTC (19:00 IST).** That gives about 92.6
hours from the start of the capture (2 Dec 16:55:28 UTC), comfortably above the
72 hours the brief asks for, and leaves the evening of 6 Dec and the morning of 7 Dec
for the final test and the write-up. Anything recorded after 13:30:00 is ignored by
the research code, so the exact moment the collectors are switched off doesn't matter.

**The holdout is 5 Dec 19:00:00 UTC to 6 Dec 13:30:00 UTC** (18.5 hours, 20.0% of
the capture). The exact 20% point is 18:59:06; I rounded to the minute so the
boundary is easy to read and check. It is fixed now, before any model exists, so I
can't move it after seeing results.

Rules that go with it:

- Everything before 19:00:00 is the development period: the 5 walk-forward folds,
  tuning and feature checks all happen inside it.
- A development row is dropped if its target looks past 19:00:00 (the last 30 s for
  the 30 s target, the last 5 s for the 5 s target), so no training label is taken
  from holdout prices.
- Holdout rows may use features computed from data before 19:00:00. That is past
  information a live model would have, not leakage.
- The holdout is scored once, after I write "freeze" in this file with the final
  choice of models. The code refuses to load holdout rows unless asked explicitly.

## 3. Extra model families, added after the first fold results (4 Dec 2026)

After seeing the first fold results of (a)–(d) on about 24 hours of data, I decided to
try more network designs. They are **exploratory**: the test in entry 1 is unchanged and
stays the main result.

- **Other activations and more dropout:** the same feed-forward network with ReLU,
  LeakyReLU, GELU, ELU, SiLU or tanh, and dropout up to 0.5 (six families).
- **RNN:** a GRU or LSTM reading the feature vectors of the last 10, 30 or 60 seconds.
  The data is a time series, so a model that sees the sequence might find more than the
  fixed windows I engineered.
- **Transformer:** a small Transformer encoder over the same last-10/30/60-second sequence.

Rules, fixed before running them:

- Each family gets 20 settings, drawn once from its grid with a fixed seed: the same
  budget as ridge. Features: base + hand-made terms (the set of the best ridge, (b)).
  Same folds, scores and early-stopping rule as the networks in entry 1.
- Trying more families makes the best one look better by luck. So a new family counts as
  beating network (d) only if it wins in at least 4 of 5 folds **and** its mean gain is
  larger than its standard error.
- To score every model on identical rows, all models (ridge and networks included) now
  skip rows without 60 s of gap-free history before them: 177 of 86,830 rows (0.2%).
  (a)–(d) were re-run on these rows.
- Attention weights are not used as evidence of how features relate. That question is
  answered with permutation importance on the chosen model.
- Which models are scored on the holdout is fixed in the Freeze entry, before scoring.

## 4. Sequence models on raw returns, added after the entry-3 results (4 Dec 2026)

The entry-3 RNN and Transformer read sequences of my engineered features. To test whether
a sequence model can learn its own features, or whether my hand-built windows are doing
the work, I re-run both on **raw inputs only**. This is exploratory, like entry 3.

- **Inputs, per second of look-back:** the 1-second log returns of spot, Binance perp and
  Bybit perp, plus queue imbalance. No windows, z-scores, order flow or hand-made terms.
  (`spot_move_1` is added to the feature file for this; no other model uses it.)
- **Everything else is identical to the entry-3 twins:** the same 20 settings
  (look-back 10, 30 or 60 s), folds, test rows, early stopping and scores. The feature
  file is rebuilt with the same end time as before (3 Dec 18:24:29 UTC), so the rows match.
- **Reading the result:** if the raw-input models match their engineered twins, the
  networks can find the signal on their own. If they fall clearly short, the engineered
  windows (especially the 300 s ones, which a 60 s look-back cannot see) are carrying it.
  Same rule as entry 3: a difference counts only with 4 of 5 fold wins and a mean
  difference larger than its standard error.

## 5. Two one-input comparison models, added after the entry 3–4 results (5 Dec 2026)

While checking the fold results I fitted the simplest possible models, using
queue imbalance alone, and they did as well as the best networks. They are now
the reference that everything else has to beat, so I'm naming them here, before
the full-data re-run and before the holdout.

- **(e) Queue-imbalance line:** predicted move = a + b × queue imbalance.
- **(f) Queue-imbalance curve:** predicted move = a + b·q + c·q² + d·q³, where q is
  queue imbalance (the cubic from entry 1).

Both are fitted by ordinary least squares on each fold's training rows, with no
tuning, and scored on the same folds, rows and metrics as every other model.
They were added after I saw results, so they don't change the pass/fail rules in
entry 1. They change how the result is read:

- If a network beats ridge but not (e)/(f), its edge is that it handles one simple
  signal better than an 18-input ridge does, not that it finds new structure.
- If a network beats (f) as well, by the rule in entry 3 (at least 4 of 5 folds
  and a mean gain larger than its standard error), it has found something beyond
  queue imbalance.

**Which inputs the models use (permutation importance, promised in entry 3).**
On the chosen network and on ridge (b), each input is shuffled in turn on each
fold's test rows, the model is scored again without retraining, and the drop in
R² is its importance (averaged over 5 shuffles, with the spread). Inputs that
carry the same information are also shuffled together as a group: queue
imbalance, depth imbalance, the cubed term and imbalance-per-movement.

(e) and (f) will be scored on the holdout alongside the models named in the
Freeze entry.

## 6. Calm/busy regime buckets, added after the entry 5 results (5 Dec 2026)

My hypothesis says the queue-imbalance effect depends on how calm the market is, and the
fold results show the models fail when they move from calm hours to busy ones. The only
calmness input so far is `vol_30`, which looks back just 30 seconds, while the calm and
busy periods last hours. This entry tests whether a slow regime measure helps. It is
exploratory, like entries 3–5.

- **Regime measure (past data only):** `rv_15m` and `rv_60m`, the square root of the
  average of `vol_30`² over the last 15 and 60 minutes of rows (bp per 30 s).
- **Buckets:** calm / normal / busy = terciles of `rv_15m`, with the cut-offs set from
  each fold's training rows only.
- **Three tests, each against its own version without regimes:**
  - **(f) per bucket** vs (f): a separate queue-imbalance cubic for each bucket.
  - **Ridge (b) + regime** vs ridge (b): adds the two bucket dummies and their products
    with queue imbalance and its cube; the same 20 penalties.
  - **tanh network + regime** vs the tanh network (entry 3): adds `log rv_15m` and
    `log rv_60m` as inputs and lets the network form its own buckets; the same 20 settings.
- **Rule:** a regime version counts as better only with at least 4 of 5 fold wins and a
  mean gain larger than its standard error. Same folds, rows and scores as everything else.

## 7. Transformer with a multi-horizon decoder, smaller batches and learning-rate schedules (5 Dec 2026)

Exploratory, like entries 3–6, and for the 5 s target only. It tests three training and
architecture changes on the best Transformer from entry 3 (10 s look-back, width 32,
4 heads, 2 encoder layers, dropout 0.3), all at once:

- **Decoder:** one Transformer decoder layer with 6 learned queries, one per horizon of
  5, 6, 7, 8, 9 and 10 s, cross-attending to the encoder output. Each query outputs the
  predicted spot move to that horizon. The training loss is the mean of the six squared
  errors. The 6–10 s labels are built from the spot 1-second returns.
- **The 5 s forecast** is a weighted combination of the six outputs, with the weights
  fitted by least squares on each fold's validation slice (never the test rows). The plain
  5 s output is reported as well.
- **Batch size 128** instead of 512.
- **Learning rate and schedule, 16 settings:** rates 0.0001, 0.0003, 0.001, 0.003 ×
  schedules constant, cosine decay, 1-epoch warm-up then cosine, and halve-on-plateau.
- **Leakage guard:** the labels look up to 10 s ahead, so every training row whose
  10-second label window reaches the validation slice or the test fold is dropped. The test
  rows are unchanged.
- **Rule:** compared with the entry-3 Transformer and with (f) by the same rule
  (at least 4 of 5 fold wins and a mean gain larger than its standard error).

**Correction to entry 7 (5 Dec 2026, after the first run failed).** The first run, 13 of the
16 settings before I stopped it, scored about zero or below on every setting (best 5 s output
+0.10%, against 1.92% for the entry-3 Transformer with the same encoder). Checks on
synthetic data found three faults in the design, not in the market:
1. The fitted combination weights were unstable, because the six outputs are nearly
   identical (e.g. −21 on 6 s and +13 on 10 s). **Now fixed weights 6:5:4:3:2:1, summing to 1**,
   so the 5 s prediction counts most (my choice), and the training loss uses the same weights.
2. With batch 128 the model overfitted before the once-per-pass validation check. **Validation
   is now checked 4 times per pass**, stopping after 1.5 passes without improvement.
3. The horizon queries had to find the latest second through attention. **Each query now
   starts from the encoder state at the latest second** plus its learned horizon embedding.
Same 16 settings, folds, rows and rule. The first run's results stay in this record.

## 8. Volatility-scaled training and a fixed average of three models (5 Dec 2026)

Exploratory, like entries 3–7.

**A. Volatility-scaled targets.** In busy hours the 5 s move varies about 10× more than
at night, so squared-error training is dominated by the noisiest periods. Each model is
re-trained on the scaled move z = y / s, with s = max(`rv_15m`, 0.5 bp) (entry 6, past
data only), and its prediction is scaled back, ŷ = ẑ · s. Scoring is unchanged: R²
against zero on the raw move y. Applied to four models, each compared with its own
unscaled version:
- (f) → **(f)-vs**: the same cubic, fitted by least squares on z.
- ridge (b) → **ridge (b)-vs**: the same 20 penalties.
- tanh network → **tanh-vs**, and Transformer → **Transformer-vs**: the same 20 settings
  as their unscaled versions.

**B. One fixed average.** The equal-weight average of three models' predictions: (f), the
tanh network and the Transformer (entry 3), each with the setting already chosen. The
members and weights are fixed here, before it is scored, and are not changed afterwards.

**Rule:** the same as before. A version counts as better only with at least 4 of 5 fold
wins and a mean gain larger than its standard error, against its own unscaled version and
against (f).

**Result note to entry 8 (5 Dec 2026).** Volatility scaling made (f), ridge (b) and the tanh
network much worse on the development folds: (f) fell from 1.90 to −2.22, ridge (b) from
1.11 to 0.07, and the tanh network from 1.94 to 0.81. Its busy folds went negative.
Since all three failed in the same way, I did not spend GPU time on **Transformer-vs**. The
code is there, but it was not run. The likely reason is that the queue-imbalance effect in bp
does not grow with volatility, so scaling it up in busy hours over-predicts.

## 9. A finer view of the last two seconds (100 ms), and the average extended with it (5 Dec 2026)

Exploratory, like entries 3–8. Every model so far sees the market once per second, and they
all stop at about the level of the one-input curve (f). The idea tested here is that the
missing information is *inside* the last second, in how the queue and trades changed just
before now, rather than further back in time.

- **Sub-second inputs:** for each prediction second t, the 20 buckets of 100 ms in [t − 2 s, t)
  (information boundary unchanged: only records received before t). Per bucket: spot queue
  imbalance and spot top-10 depth imbalance (last value), spot mid change, spot spread,
  order-flow imbalance (scaled by depth), signed spot taker volume, and perp mid change.
  Values are carried forward at most 5 s.
- **Model (C):** a Transformer encoder over the 20 sub-second buckets. Its state at the latest
  bucket is joined with the 20 per-second features of entry 1 and passed to a small head.
  20 settings drawn with a fixed seed (width, heads, layers, dropout, learning rate), the same
  folds, rows, early stopping and scores as everything else. It is compared with the tanh
  network (the same per-second features, without the sub-second view) and with (f).
- **B2:** the equal-weight average of the entry-8 members ((f), tanh network, Transformer) plus
  C, fixed now, before C is scored.
- **Rule:** at least 4 of 5 fold wins and a mean gain larger than its standard error.

**Result note to entry 9 (5 Dec 2026, development folds, data up to 3 Dec 18:24 UTC).**
C scored 1.86 at 5 s (5.32, 2.12, 0.52, 0.43, 0.90), against 1.94 for the tanh network
(2/5 folds) and 1.90 for (f) (2/5 folds), and 0.04 at 30 s. Adding it to the average changed
nothing: B2 = 2.04, the same as B in every fold to ±0.01. The 100 ms view of the last two
seconds adds no measurable information beyond the current queue imbalance.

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
