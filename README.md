# BTC Short-Horizon Alpha — Raven Trading challenge

**Name:** Soubhagya Sekhar Mohapatra  
**Email:** ssm.allrounder@gmail.com

A live collector for Binance BTCUSDT spot and USDⓈ-M perpetual market data, ~92 hours of capture,
and a test of one research question: **can a small neural network forecast the 5-second and
30-second spot mid-price move better than ridge regression on the same features?**
(Brief §11, idea 11.) Everything is validated walk-forward with purging, and the last 20% of the
capture was held back and scored once, after the choices were frozen.

**Answer: no.** On the holdout (5 Dec 19:00 to 6 Dec 13:30 UTC, scored once after the Freeze),
every model forecasts about 1.1% of the 5 s variance, and the pre-registered network (d) scored
0.06 pp *below* ridge (b) on the same features (90% interval −0.14 to −0.00). Almost all of the
signal is the current queue imbalance at the touch: a one-input cubic in it (f) matches the
networks. An early advantage of the networks on the first day of data shrank on the full
development data and was gone on the holdout. At 30 s nothing beats a zero forecast.

## Headline

Holdout, 5 s ahead, 66,218 one-second rows (full tables: [`reports/holdout.md`](reports/holdout.md)):

| Model | R² vs zero | IC | Dir. acc. (>1 bp moves) |
|---|---|---|---|
| (a) ridge, 18 base features | 1.07% | 0.108 | 56.4% |
| (b) ridge, base + 2 hand-made terms | **1.15%** | 0.110 | 56.5% |
| (c) network, base | 1.10% | 0.106 | 56.5% |
| (d) network, base + hand-made | 1.08% | 0.105 | 56.2% |
| (e) queue imbalance only, straight line | 1.05% | 0.102 | 56.3% |
| (f) queue imbalance only, cubic | 1.05% | 0.103 | 55.9% |
| Transformer | 0.99% | 0.103 | 55.9% |
| tanh network + regime inputs | 0.49% | 0.089 | 55.1% |
| B: average of (f), tanh network, Transformer | 1.14% | 0.108 | 56.2% |

| Question (5 s) | Difference in R² | 90% block-bootstrap interval |
|---|---|---|
| Network beats ridge? (d) − (b) — **primary** | −0.06 pp | −0.14 to −0.00 |
| Network beats ridge, base features? (c) − (a) | +0.04 pp | −0.02 to +0.09 |
| Network adds beyond the imbalance curve? (d) − (f) | +0.03 pp | −0.07 to +0.15 |
| Average B beats (f)? | +0.09 pp | +0.03 to +0.16 |

At 30 s every model is at or below zero (best: (e) −0.06%); the networks are clearly worse
((c) − (a) −0.67 pp, interval −0.89 to −0.40).

## What I built

| Part | Where | What it does |
|---|---|---|
| Collector | [`collector/`](collector/README.md), `config/` | Three processes. (1) Required data: spot + perp quotes, aggregate trades, depth10. (2) Our own local order book from the diff-depth stream, self-checked every 30 min. (3) Extras: mark price/funding, liquidations, ETHUSDT, Bybit. Both timestamps on every row, atomic Parquet part files, silence watchdog, planned 23 h rotation with overlap. Ran under Windows Task Scheduler with automatic restarts. |
| Data-quality report | `research/quality.py`, `research/archive_check.py` | Coverage, gaps, duplicates, missing trade ids, book sanity, clock drift, cross-venue checks; plus an id-by-id comparison against Binance's own trade archive. |
| Features | `research/features.py`, `research/features_fine.py` | A 1-second grid with 18 base features + 2 hand-made terms (DECISIONS 1), built only from data received before each second (`ts_local < t`). Targets: spot log-mid move over the next 5 s and 30 s, in bp. A 100 ms view of the last 2 s for one model. |
| Split | `research/split.py` | Development / holdout files written separately; the holdout loader refuses to run until DECISIONS.md has a "Freeze" entry. 5 purged, expanding walk-forward folds on development. |
| Models | `research/ridge.py`, `nn.py`, `deep.py`, `reference.py`, `regime.py`, `multihorizon.py`, `fine.py`, `combine.py` | Ridge (a, b), the pre-registered networks (c, d), two one-input reference models (e, f), and the exploratory families in DECISIONS 3–9. Each family gets the same budget: 20 settings, chosen on mean fold R². |
| Evaluation | `research/compare.py`, `importance.py`, `holdout.py` (results: `reports/comparison_full.md`, `importance.md`, `holdout.md`) | Fold-by-fold comparisons with a fixed rule (wins ≥ 4/5 folds and mean gain > its standard error), permutation importance, and the one-time holdout score with block-bootstrap intervals. |
| Notebook | `notebooks/report.ipynb` | The narrative: question, data, validation, results, holdout, costs. Reads saved results only. |

## How to run it

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -e ".[dev,nn]"
pytest                                            # 65 tests

# 1. Capture (see collector/README.md for Windows scheduling)
python -m collector --config config/collector.toml

# 2. Data quality
python -m research.quality                        # -> reports/data_quality.md
python -m research.archive_check                  # -> reports/archive_check.md

# 3. Features (development and holdout files)
python -m research.features
python -m research.features_fine

# 4. Models on the development folds (GPU optional; notebooks/colab_all.ipynb runs them on Colab)
python -m research.ridge && python -m research.reference && python -m research.nn
python -m research.deep --family mlp_tanh --family mlp_tanh_regime --family transformer
python -m research.combine && python -m research.compare

# 5. Holdout, once, after the Freeze entry in DECISIONS.md
python -m research.holdout                        # -> reports/holdout.md
```

**Sample data.** `sample_data/raw_sample.zip` is 10 minutes of the raw BTCUSDT capture (bbo, trades,
depth10, local book; 4 Dec 12:00 UTC) with that day's event log, in the collector's folder layout.
`sample_data/features/features_dev.parquet` is the last 3 hours of development features, enough to run
the models: `python -m research.ridge --features sample_data/features --out sample_data/results`.

## Data quality

Full report: [`reports/data_quality.md`](reports/data_quality.md); id-by-id check against Binance's
own trade archive: [`reports/archive_check.md`](reports/archive_check.md); what caused each gap:
[`docs/capture_log.md`](docs/capture_log.md).

- **Span.** 2 Dec 16:55 to 6 Dec 13:30 UTC is used (about 92.6 h; the collectors kept running to 14:34).
  543 million BTC quotes, 55 million BTC aggregate trades, 6.6 million depth10 snapshots.
- **Gaps.** The required streams cover 99.87–99.90% of all seconds. There are two real gaps: 39 s for a
  planned restart (2 Dec 18:54) and 4 min 37 s when the laptop went to sleep (3 Dec 09:04–09:08), after
  which power settings were changed. Every other silence is 8 s or less: mostly the perp `/public`
  route dropping the connection (15 times, "no close frame") and reconnecting within about a second.
- **Missing trades.** 99.86% of spot and 99.88% of perp aggregate-trade ids were received. Every missing
  id falls in those two gaps (21,780 spot, 45,726 perp), and Binance's archive agrees id for id: 100%
  from 4 Dec on, nothing unexpected or mismatched. The holdout period is complete.
- **Duplicates.** At most 0.001% of rows (e.g. 994 of 398 million perp quotes), from the overlap at
  planned connection rotations; dropped by id before features are built.
- **Quotes.** No crossed, locked or non-positive quotes. Median spread $0.01 on spot (mean 0.12 bp) and
  $0.10 on the perp (0.06 bp).
- **Local order book.** Valid 99.91% of the time. 361 of 362 half-hourly self-checks matched a book
  rebuilt from a fresh snapshot. Where our book and Binance's depth10 snapshot carry the same update
  id, the top 10 levels are identical in 99.95% of cases on spot (3,331,389 of 3,332,915) and 100% on
  the perp (233,758).
- **Clock.** The laptop clock lost about 72 ms per hour, because the Windows Time service was not
  running; by 3 Dec 16:00 UTC it was 1.75 s behind Binance. Once the service was started, the clock
  stepped forward 1.8 s and then stayed within about −65 to +30 ms. Every stream is stamped by the same
  clock, so this cannot create look-ahead; it only shifts measured latency.
- **One anomaly, unexplained.** For about 10 minutes (4 Dec 23:10–23:20 UTC) perp quotes arrived 55–90 s
  after their exchange timestamps, with no gap in our receive times, so it was not our clock jumping.
  The likeliest cause is a delayed Binance feed. The rows are kept: perp features there are stale,
  which costs accuracy but cannot leak, because features and targets both use receive time.
- **Cross-venue.** The perp mid averaged 4.7 bp below spot; Bybit spot stayed within 0.3 bp of Binance spot.

## What I found

1. **The signal is the queue imbalance at the touch, and little else.** Shuffling the imbalance inputs
   costs ridge (b) 0.71 pp and the networks about 1.1 pp of R², more than each model's whole score
   (0.52–0.64%). The only other input that matters is the spot move over the last 5 s (0.15–0.20 pp,
   the same for all three models); everything else is within noise
   ([`reports/importance.md`](reports/importance.md): full development data, run after the Freeze,
   no holdout data). The effect is mildly curved (a cubic beats a line in
   every development fold) but the curve adds almost nothing on the holdout.
2. **The networks did not beat ridge.** On the first ~25 h they did, in every fold (+0.67 pp). On the full
   development data the gain shrank to +0.12 ± 0.09 pp (3/5 folds, failing the rule fixed in advance), and
   on the holdout ridge was slightly better. The early "win" came from the first, most predictable hours;
   more data and the holdout removed it. My hypothesis (a curved, regime-dependent effect a network can
   exploit) is not supported at this sample size.
3. **More architecture didn't help.** Other activations, GRU/LSTM, a Transformer (encoder and
   multi-horizon decoder), raw-return inputs, volatility-scaled targets and a 100 ms view of the last
   two seconds all landed at or below the one-input curve (DECISIONS 3–9). Regime inputs hurt badly on
   the holdout (0.49%), probably because regime values outside the training range break them, as
   DECISIONS 6 found on development.
4. **Predictability drifts.** R² against zero ranged from about 0.2% to 5% between 12-hour folds. Any single
   number here is one draw from a moving target.
5. **It would not pay a taker.** On a development fold the best forecasts earned under about 1 bp per
   trade before costs, against a retail taker fee of about 5 bp; it is a market-maker's signal at best
   (break-even curve on the holdout in the notebook).

## What I would do with another week (ranked)

1. **Re-tune every family on the full development data.** Only ridge, (e)/(f), (c)/(d) and the Transformer
   were re-run on it before the deadline; the tanh networks kept settings chosen on the first ~25 h.
2. **A longer capture** (2–3 weeks), so the folds span several volatility regimes and the holdout is not one
   18-hour period.
3. **Model the queue directly**: depletion rates and queue size relative to typical trade size, rather than
   more layers on the same 20 features.
4. **A proper maker simulation** with queue position and fill probability, since that is the only way this
   signal could be traded.
5. **Investigate the 4 Dec 23:10 UTC feed delay** and add a live latency alarm to the collector.

## What I'd change about what I did

- **Run the full-data folds before exploring.** I explored eight model families on the first day of data,
  where the networks looked better than they were. Rebuilding features on the full development set first
  would have shown the smaller gap before I spent time on architectures.
- **Budget compute for the deadline.** The full re-run was planned for the final day and depended on free
  GPU quota; one rerun was cut short. Running it the evening the capture ended would have avoided that.
- **Scale-test the data-quality report early.** It worked on one day of data and ran out of memory on four.
- **Fewer, sharper experiments.** Several families tested variations of the same idea; one well-designed
  ablation of the imbalance features would have answered more.

## Repository layout

| Path | What it is |
|---|---|
| `collector/` | Live WebSocket → Parquet collector ([collector/README.md](collector/README.md)) |
| `config/` | Collector configs: required capture, local book, extras |
| `research/` | Features, split, models, evaluation (importable; the notebooks only call it) |
| `scripts/` | Windows scheduling, sample-data zip, Colab notebook generators, evening run script |
| `notebooks/` | The narrative notebook and the Colab runners |
| `reports/` | Data-quality report, archive check, comparison, importance, holdout results |
| `docs/` | Capture log |
| `tests/` | Tests (`pytest`) |
| `DECISIONS.md` | Running log of choices, written before each result |
| `AI_USAGE.md` | Where AI was used (brief §7.2) |
