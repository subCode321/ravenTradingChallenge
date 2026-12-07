# BTC Short-Horizon Alpha — Raven Trading challenge

**Name:** Soubhagya Sekhar Mohapatra  
**Email:** ssm.allrounder@gmail.com

A live collector for Binance BTCUSDT spot and USDⓈ-M perpetual market data, ~92 hours of capture,
and a test of one research question: **can a small neural network forecast the 5-second and
30-second spot mid-price move better than ridge regression on the same features?**
(Brief §11, idea 11.) Everything is validated walk-forward with purging, and the last 20% of the
capture was held back and scored once, after the choices were frozen.

<!-- TBD after the holdout: 3-4 sentence answer with the headline numbers. -->

## Headline

<!-- TBD: holdout table (5 s and 30 s), (d) − (b) with its 90% interval, (d) − (f), B − (f). -->

## What I built

| Part | Where | What it does |
|---|---|---|
| Collector | [`collector/`](collector/README.md), `config/` | Three processes. (1) Required data: spot + perp quotes, aggregate trades, depth10. (2) Our own local order book from the diff-depth stream, self-checked every 30 min. (3) Extras: mark price/funding, liquidations, ETHUSDT, Bybit. Both timestamps on every row, atomic Parquet part files, silence watchdog, planned 23 h rotation with overlap. Ran under Windows Task Scheduler with automatic restarts. |
| Data-quality report | `research/quality.py`, `research/archive_check.py` | Coverage, gaps, duplicates, missing trade ids, book sanity, clock drift, cross-venue checks; plus an id-by-id comparison against Binance's own trade archive. |
| Features | `research/features.py`, `research/features_fine.py` | A 1-second grid with 18 base features + 2 hand-made terms (DECISIONS 1), built only from data received before each second (`ts_local < t`). Targets: spot log-mid move over the next 5 s and 30 s, in bp. A 100 ms view of the last 2 s for one model. |
| Split | `research/split.py` | Development / holdout files written separately; the holdout loader refuses to run until DECISIONS.md has a "Freeze" entry. 5 purged, expanding walk-forward folds on development. |
| Models | `research/ridge.py`, `nn.py`, `deep.py`, `reference.py`, `regime.py`, `multihorizon.py`, `fine.py`, `combine.py` | Ridge (a, b), the pre-registered networks (c, d), two one-input reference models (e, f), and the exploratory families in DECISIONS 3–9. Each family gets the same budget: 20 settings, chosen on mean fold R². |
| Evaluation | `research/compare.py`, `importance.py`, `holdout.py` | Fold-by-fold comparisons with a fixed rule (wins ≥ 4/5 folds and mean gain > its standard error), permutation importance, and the one-time holdout score with block-bootstrap intervals. |
| Notebook | `notebooks/` | <!-- TBD: the narrative notebook --> |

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

**Sample data.** <!-- TBD: sample_data/ zip, size, and how to point the pipeline at it. -->

## Data quality

<!-- TBD: summary from reports/data_quality.md -->

Compared trade by trade with Binance's own archive (`reports/archive_check.md`):

- From 4 Dec onwards we received **100%** of aggregate trades on both spot and perp, with no unexpected or mismatched trades.
- There were two blind spots, both early: about 35 s on 2 Dec at 18:54 UTC, and about 4½ minutes on 3 Dec from 09:04 to 09:08 UTC (3 Dec: 99.5%).
- The holdout period (5 Dec 19:00 to 6 Dec 13:30 UTC) is complete.

## What I found

<!-- TBD after the full-data runs -->

## What I would do with another week (ranked)

<!-- TBD -->

## What I'd change about what I did

<!-- TBD -->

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
