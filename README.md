# BTC Short-Horizon Alpha — Raven Trading challenge

**Name:** Soubhagya Sekhar Mohapatra  
**Email:** ssm.allrounder@gmail.com

Live capture of Binance BTCUSDT spot and USDⓈ-M perpetual market data, and a model that forecasts the spot mid-price 5 and 30 seconds ahead, with an honest evaluation.

> **Status (2 Dec 2026):** collector being built. Research pipeline, notebook and results to follow.

## Repository layout

| Path | What it is |
|---|---|
| `collector/` | Live WebSocket → Parquet collector ([collector/README.md](collector/README.md)) |
| `config/collector.toml` | Required capture: BTCUSDT spot + perp quotes, trades, depth10 |
| `config/book.toml` | Local order books from the diff-depth streams (second process) |
| `config/extras.toml` | Mark price/funding, liquidations, ETHUSDT, Bybit (third process) |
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
