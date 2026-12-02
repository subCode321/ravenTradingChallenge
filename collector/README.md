# Collector

Captures live Binance market data for **BTCUSDT spot** and the **BTCUSDT USDⓈ-M perpetual** and writes it to Parquet. No API key or account is needed.

## What it captures

| Connection | Route | Streams | Table |
|---|---|---|---|
| `spot` | `wss://stream.binance.com:9443/stream` | `bookTicker`, `aggTrade`, `depth10@100ms` | bbo, trades, depth |
| `um_public` | `wss://fstream.binance.com/public/stream` | `bookTicker`, `depth10@100ms` | bbo, depth |
| `um_market` | `wss://fstream.binance.com/market/stream` | `aggTrade` | trades |

Every row carries **`ts_local`** (our receive time, µs UTC, stamped before parsing) and **`ts_exchange`** (Binance event time, µs UTC). `ts_exchange` is null where Binance doesn't send one: **spot `bookTicker` and spot partial depth have no exchange timestamp**, only an update id. Schemas are in [`schemas.py`](schemas.py).

## Design decisions

- **One connection per futures route.** In 2026 Binance split USD-M futures into `/public` (book data) and `/market` (trades, mark price, liquidations). A stream sent to the wrong route connects without error and then delivers nothing, so the routes are configured separately in `config/collector.toml`.
- **Silence watchdog.** If any stream sends nothing for `silence_timeout_s` (default 60 s), including right after connecting, the connection is closed and reopened, and the event log names the stream. That way a dead subscription is noticed, not just a dead socket.
- **Reconnects.** An unexpected drop reconnects with backoff (1 s, doubling up to 60 s while connections fail). There is a gap at that seam; it is logged in the event log for the data-quality report.
- **Planned 23 h rotation with overlap.** Binance closes every connection at 24 h. Before that, the collector opens a new connection, waits until every stream on it is delivering, and only then closes the old one, so a planned seam leaves no gap. The overlap produces duplicate rows, which are dropped later by `update_id` / `agg_id`.
- **Keepalive.** The `websockets` library answers Binance's pings automatically and sends its own every 20 s, so a half-dead TCP connection is detected within about 80 s.
- **Storage.** Rows are buffered in memory and written every `flush_interval_s` (default 60 s) as new, immutable, zstd-compressed Parquet part files, partitioned by `table/venue/symbol/date/hour` of `ts_local`. Each file is written to `.tmp` and then renamed, so a crash or power cut loses at most the last minute and never leaves a corrupt file.
- **Depth, two ways.** The main process records Binance's `depth10@100ms` snapshots (top 10 levels, ready-made). A second process ([below](#local-order-book-second-process)) maintains our own book from the incremental diff stream. The snapshots then act as an independent check on our book.
- **Clock.** Receive times come from the PC's wall clock ([`clock.py`](clock.py)). Before Python 3.13, `time.time()` on Windows ticks only every ~15.6 ms, so on those versions the collector calls the Windows API `GetSystemTimePreciseAsFileTime` directly (about 1 µs). It sanity-checks that clock against Python's before using it. Clock skew against Binance is visible later as `ts_local - ts_exchange` on the streams that have both.
- **Not in OneDrive.** The collector warns if the data folder is inside OneDrive, because sync can lock files mid-write and would upload gigabytes.

## Local order book (second process)

`config/book.toml` runs a separate collector process that keeps a **local order book** for spot and perp, built from `btcusdt@depth@100ms` (incremental changes) plus a REST snapshot, and writes the top 20 levels per side to the `book` table. It is a separate process so that starting or restarting it never interrupts the main capture. Logic: [`book.py`](book.py) (pure sync rules) and [`booktracker.py`](booktracker.py) (snapshots, rows, self-checks).

- **Binance's sync rules, which differ by market.** Spot: drop events with `u <= lastUpdateId`; the first kept event must satisfy `U <= lastUpdateId + 1 <= u`; afterwards each event's `U` must equal the previous `u + 1`. Futures: drop `u < lastUpdateId`; the first event must satisfy `U <= lastUpdateId <= u`; afterwards each event's `pu` must equal the previous `u`. Any break means an event was missed and the book is wrong.
- **Validity flag.** One `book` row is written per applied event while the book is valid. When it stops being valid (missed event, crossed book, disconnect), one row with `book_valid = False` and empty levels marks the moment, and the book resyncs from a fresh snapshot. Downstream, everything between an invalid row and the next valid row is unusable.
- **Information boundary.** Events that arrive while waiting for a snapshot are buffered and replayed. The resulting book is written with `ts_local` = the time the snapshot arrived, not back-dated to when the buffered events were received, because that state wasn't available any earlier in real time.
- **Periodic refresh with a self-check.** A level that never changes after the snapshot is only known from the snapshot, so staleness can creep in. Every 30 minutes a second book is synced from a fresh snapshot in the background. When both books have applied the same update id, their top levels are compared, the result is logged (`book_refresh_check`, `top_levels_match`), and the fresh book takes over. There's no gap, and it measures whether the running book had drifted.
- **Reconnects** always start a fresh book; the old one is marked invalid. On a planned 23 h rotation the new connection only takes over once its book is valid.
- **Tests** (`tests/test_book.py`, `tests/test_book_e2e.py`): the sync rules for both markets, plus end-to-end runs against a fake exchange that keeps a true book. Every valid row written must equal the true book at that update id, including after a deliberately dropped event and across refreshes.

## Extra data (third process)

`config/extras.toml` captures optional data (brief §2.2, "up to you") in its own process, so starting it never interrupts the required capture:

| Data | Source | Table | Why |
|---|---|---|---|
| BTC/ETH perp mark price, index price, funding rate, next funding time | Binance `<sym>@markPrice@1s` (`/market`) | `mark` | Regimes around funding times; spot–perp–index relationships |
| BTC/ETH perp liquidations | Binance `<sym>@forceOrder` (`/market`) | `liquidations` | Forced flow (idea #9) |
| ETHUSDT spot + perp quotes, trades, depth10 | Binance, same streams as BTC | `bbo`, `trades`, `depth` | Cross-asset signals |
| BTCUSDT spot + linear perp top of book and trades | Bybit v5 `orderbook.1`, `publicTrade` | `bbo`, `trades_bybit` | Does another venue lead Binance? (idea #4) |

- **Liquidations are a sample, not a census.** Binance pushes at most one liquidation per symbol per second, the largest in that window. Any analysis has to treat the series as "largest liquidation each second, if any", not total forced flow.
- **Sparse streams.** Liquidations can be silent for minutes, so they are listed in `sparse_streams`: excluded from the silence watchdog. They share a connection with the steady mark-price stream, so a dead or mis-routed connection is still caught.
- **Bybit protocol.** Bybit subscribes by message (`{"op": "subscribe", "args": [...]}`), not in the URL, and expects an application-level `{"op": "ping"}` every 20 s. A rejected subscription is logged (`subscribe_failed`) and the connection is retried. Level-1 order book messages are always full snapshots, so each one becomes one `bbo` row. `ts_exchange` is Bybit's `ts` (when its system produced the message) and `ts_txn` is `cts` (matching-engine time).
- **Bybit trades** go in their own table because Bybit trade ids are strings. `is_buyer_maker` is derived from the taker side, so it means the same thing as Binance's.

## Running on Windows

1. Install **Python 3.11+** from python.org (3.12 is fine; the collector reads the precise Windows clock itself) and tick "Add python.exe to PATH".
2. Get the code into a folder **outside OneDrive** (not Desktop or Documents if those sync) and install it:
   ```powershell
   mkdir C:\dev
   git clone https://github.com/subCode321/ravenTradingChallenge.git C:\dev\ravenTradingChallenge
   cd C:\dev\ravenTradingChallenge
   python -m venv .venv
   .venv\Scripts\activate
   pip install -e ".[dev]"
   ```
3. Stop the laptop sleeping. The collector already asks Windows not to sleep while it runs, but closing the lid can still sleep the laptop. In *Control Panel → Power Options → Choose what closing the lid does*, set "When I close the lid" to **Do nothing** (Plugged in). Keep it plugged in.
4. Sync the clock: *Settings → Time & language → Date & time → Sync now*.
5. Start it:
   ```powershell
   python -m collector --config config/collector.toml
   ```
   Leave the window open. After a minute it prints message rates for each stream. **All six streams should show a non-zero rate.** Press `Ctrl+C` to stop; it writes whatever is buffered before exiting.

If it stops (crash, reboot, Windows Update), just run the same command again. New data goes into new files, and the gap is recorded in the event log.

6. Start the order-book process in a **second** PowerShell window (same folder, activate the venv again):
   ```powershell
   python -m collector --config config/book.toml
   ```
   Within a few seconds it should log `book is live` for both `spot_book` and `um_book`. Its logs go to `logs\book\`.
7. Start the extras process in a **third** window:
   ```powershell
   python -m collector --config config/extras.toml
   ```
   Five connections should connect. After a minute the stats should show every stream except liquidations with a non-zero rate. Liquidations only appear when one happens. Logs go to `logs\extras\`.

## Keeping it running unattended (Windows)

There are three layers of protection:

- **Inside the collector:** dropped connections, silent streams and Binance's 24 h disconnect are all handled by reconnecting (see Design decisions).
- **Around the collector:** if the Python process itself exits (crash, unhandled error), [`run_forever.ps1`](../scripts/run_forever.ps1) restarts it after 5 s, backing off to 5 min if it keeps failing at once. Each restart is appended to `logs/restarts.log` for the data-quality report.
- **Around Windows:** [`install_tasks.ps1`](../scripts/install_tasks.ps1) registers the three collectors as **background scheduled tasks**. They start when Windows boots, even before anyone logs in, and have no terminal window. A Windows Update restart, a Windows Terminal update or an accidental window close can't stop them.

```powershell
# once, from an Administrator PowerShell: install and start the three background tasks
powershell -ExecutionPolicy Bypass -File scripts\install_tasks.ps1

# any time: are they running, and is fresh data landing?
powershell -ExecutionPolicy Bypass -File scripts\status.ps1

# stop everything (e.g. before pulling new collector code); start again afterwards with
#   Get-ScheduledTask -TaskName "RavenCollector-*" | Start-ScheduledTask
powershell -ExecutionPolicy Bypass -File scripts\stop_all.ps1
```

Each collector holds a lock file (`<log_dir>/collector.lock`), so a second copy with the same config refuses to start. A background task and a manually opened window can never both write. `scripts\start_all.ps1` is the window-based alternative, if you'd rather watch the output live.

Also pause Windows Update for the capture week (Settings → Windows Update → Pause updates) and keep the laptop plugged in.

## Where things go

- `data/<table>/<venue>/BTCUSDT/<date>/<hour>/part-*.parquet`: the data (git-ignored)
- `logs/collector.log`: human-readable log
- `logs/events-<date>.jsonl`: connects, disconnects with reasons, and per-minute stream stats. This is the input for the data-quality report.

Read it back with:

```python
import pyarrow.dataset as ds
bbo = ds.dataset("data/bbo", format="parquet").to_table().to_pandas()
```

## Tests

`pytest` runs the parser and writer tests, plus end-to-end tests against a local fake Binance server. Those cover the normal path, a stream that never delivers (the wrong-route case), a dropped connection, and the overlapping 23 h rotation.
