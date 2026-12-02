# BTC Short-Horizon Alpha — Raven Trading challenge

**Name:** _TODO_
**Email:** _TODO_

Live capture of Binance BTCUSDT spot and USDⓈ-M perpetual market data, and a model that forecasts the spot mid-price 5 and 30 seconds ahead, with an honest evaluation.

> **Status (2 Dec 2026):** collector being built. Research pipeline, notebook and results to follow.

## Repository layout

| Path | What it is |
|---|---|
| `collector/` | Live WebSocket → Parquet collector ([collector/README.md](collector/README.md)) |
| `config/collector.toml` | Which streams to capture, flush/watchdog settings |
| `tests/` | Tests (run with `pytest`) |
| `AI_USAGE.md` | Where AI was used (brief §7.2) |

## Running the collector

See [collector/README.md](collector/README.md) for the full guide, including Windows.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
python -m collector --config config/collector.toml
```

Data is written under `data/` (git-ignored).
