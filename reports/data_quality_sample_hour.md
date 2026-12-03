# Data-quality report

> Sample run on one hour (3 Dec 2026, 03:00-04:00 UTC) uploaded from the capture laptop. The full-capture report is `reports/data_quality.md`.

_Generated 2026-12-03 04:07 UTC by `python -m research.quality` from `/home/claude/work/s03/data` and `/home/claude/work/s03/logs`._

## 1. Coverage

| table | venue | symbol | rows | first_utc | last_utc | hours | rows_per_s |
|---|---|---|---|---|---|---|---|
| bbo | binance_spot | BTCUSDT | 665,611 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 184.89 |
| bbo | binance_spot | ETHUSDT | 278,361 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 77.32 |
| bbo | binance_um | BTCUSDT | 1,822,215 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 506.17 |
| bbo | binance_um | ETHUSDT | 1,110,150 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 308.38 |
| bbo | bybit_linear | BTCUSDT | 98,050 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 27.24 |
| bbo | bybit_spot | BTCUSDT | 36,513 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 10.14 |
| book | binance_spot | BTCUSDT | 35,930 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 9.98 |
| book | binance_um | BTCUSDT | 35,290 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 9.80 |
| depth | binance_spot | BTCUSDT | 35,930 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 9.98 |
| depth | binance_spot | ETHUSDT | 35,544 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 9.87 |
| depth | binance_um | BTCUSDT | 33,941 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 9.43 |
| depth | binance_um | ETHUSDT | 34,671 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 9.63 |
| liquidations | binance_um | BTCUSDT | 8 | 2026-12-03 03:00:08 | 2026-12-03 03:54:49 | 0.91 | 0.00 |
| liquidations | binance_um | ETHUSDT | 11 | 2026-12-03 03:03:30 | 2026-12-03 03:58:44 | 0.92 | 0.00 |
| mark | binance_um | BTCUSDT | 3,600 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 1.00 |
| mark | binance_um | ETHUSDT | 3,600 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 1.00 |
| trades | binance_spot | BTCUSDT | 39,082 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 10.86 |
| trades | binance_spot | ETHUSDT | 13,973 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 3.88 |
| trades | binance_um | BTCUSDT | 43,978 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 12.22 |
| trades | binance_um | ETHUSDT | 23,630 | 2026-12-03 03:00:00 | 2026-12-03 03:59:59 | 1.00 | 6.56 |
| trades_bybit | bybit_linear | BTCUSDT | 51,097 | 2026-12-03 03:00:01 | 2026-12-03 03:59:59 | 1.00 | 14.20 |
| trades_bybit | bybit_spot | BTCUSDT | 28,337 | 2026-12-03 03:00:01 | 2026-12-03 03:59:59 | 1.00 | 7.88 |

## 2. Collector sessions

Process starts and stops, unexpected disconnects (with the reason the collector logged), planned 23 h rotations and failed subscriptions.

| ts_utc | process | event | conn_id | connection | reason |
|---|---|---|---|---|---|
| 2026-12-02T16:55:28.889+00:00 | main | started | - | - | - |
| 2026-12-02T17:52:41.658+00:00 | book | started | - | - | - |
| 2026-12-02T17:56:56.443+00:00 | extras | started | - | - | - |
| 2026-12-02T18:54:20.871+00:00 | main | stopped | - | - | - |
| 2026-12-02T18:54:26.938+00:00 | book | stopped | - | - | - |
| 2026-12-02T18:54:33.526+00:00 | extras | stopped | - | - | - |
| 2026-12-02T18:54:59.896+00:00 | extras | started | - | - | - |
| 2026-12-02T18:54:59.896+00:00 | book | started | - | - | - |
| 2026-12-02T18:54:59.904+00:00 | main | started | - | - | - |

Process restarts by the Windows wrapper (`logs/restarts.log`): none.

## 3. Gaps

Streams that should never fall silent. A gap is a silence longer than the stream's normal maximum (`normal_silence_s`); `silent_s_total` counts every second with no message at all, including normal ones.

| stream | span_h | normal_silence_s | abnormal_gaps | longest_gap_s | silent_s_total | coverage_pct |
|---|---|---|---|---|---|---|
| spot BTC bbo | 1.00 | 1 | 0 | 0 | 0 | 100.00 |
| perp BTC bbo | 1.00 | 1 | 0 | 0 | 0 | 100.00 |
| spot BTC depth10 | 1.00 | 1 | 0 | 0 | 0 | 100.00 |
| perp BTC depth10 | 1.00 | 1 | 0 | 0 | 0 | 100.00 |
| spot BTC local book (valid) | 1.00 | 1 | 0 | 0 | 0 | 100.00 |
| perp BTC local book (valid) | 1.00 | 1 | 0 | 0 | 0 | 100.00 |
| perp BTC mark price | 1.00 | 1 | 0 | 0 | 0 | 100.00 |
| spot ETH bbo | 1.00 | 1 | 0 | 0 | 1 | 99.97 |
| perp ETH bbo | 1.00 | 1 | 0 | 0 | 0 | 100.00 |
| Bybit spot BTC bbo | 1.00 | 3 | 0 | 0 | 92 | 97.44 |
| Bybit perp BTC bbo | 1.00 | 3 | 0 | 0 | 9 | 99.75 |

## 4. Duplicates and missing trades

Duplicates are expected where two connections overlap (planned rotation) and in Bybit's level-1 book, which re-sends an unchanged snapshot (same update id) after 3 s. Both are dropped by id downstream.

| table | venue | symbol | rows | duplicate_rows |
|---|---|---|---|---|
| bbo | binance_spot | ETHUSDT | 278,361 | 0 |
| bbo | binance_um | ETHUSDT | 1,110,150 | 0 |
| bbo | bybit_linear | BTCUSDT | 98,050 | 0 |
| bbo | binance_spot | BTCUSDT | 665,611 | 0 |
| bbo | binance_um | BTCUSDT | 1,822,215 | 0 |
| bbo | bybit_spot | BTCUSDT | 36,513 | 1 |
| trades | binance_spot | BTCUSDT | 39,082 | 0 |
| trades | binance_um | BTCUSDT | 43,978 | 0 |
| trades | binance_spot | ETHUSDT | 13,973 | 0 |
| trades | binance_um | ETHUSDT | 23,630 | 0 |
| depth | binance_spot | BTCUSDT | 35,930 | 0 |
| depth | binance_um | BTCUSDT | 33,941 | 0 |
| depth | binance_spot | ETHUSDT | 35,544 | 0 |
| depth | binance_um | ETHUSDT | 34,671 | 0 |
| trades_bybit | bybit_spot | BTCUSDT | 28,337 | 0 |
| trades_bybit | bybit_linear | BTCUSDT | 51,097 | 0 |
| book | binance_spot | BTCUSDT | 35,930 | 0 |
| book | binance_um | BTCUSDT | 35,290 | 0 |

Binance aggregate-trade ids are consecutive, so `missing` is the exact number of aggregate trades we never received.

| venue | symbol | received | expected | missing | received_pct |
|---|---|---|---|---|---|
| binance_spot | BTCUSDT | 39,082 | 39,082 | 0 | 100.00 |
| binance_spot | ETHUSDT | 13,973 | 13,973 | 0 | 100.00 |
| binance_um | BTCUSDT | 43,978 | 43,978 | 0 | 100.00 |
| binance_um | ETHUSDT | 23,630 | 23,630 | 0 | 100.00 |

Largest holes:

_none_

## 5. Book sanity

Top-of-book quotes: crossed (bid > ask), locked (bid = ask), non-positive prices or sizes.

| venue | symbol | rows | crossed | locked | non_positive | median_spread_usd | mean_spread_bp |
|---|---|---|---|---|---|---|---|
| binance_spot | BTCUSDT | 665,611 | 0 | 0 | 0 | 0.01 | 0.00 |
| binance_spot | ETHUSDT | 278,361 | 0 | 0 | 0 | 0.01 | 0.07 |
| binance_um | BTCUSDT | 1,822,215 | 0 | 0 | 0 | 0.10 | 0.02 |
| binance_um | ETHUSDT | 1,110,150 | 0 | 0 | 0 | 0.01 | 0.06 |
| bybit_linear | BTCUSDT | 98,050 | 0 | 0 | 0 | 0.10 | 0.02 |
| bybit_spot | BTCUSDT | 36,513 | 0 | 0 | 0 | 0.10 | 0.02 |

Local order book: share of time the book was valid.

| venue | invalid_marks | valid_hours | span_hours | valid_pct |
|---|---|---|---|---|
| binance_spot | 0 | 1.00 | 1.00 | 100.00 |
| binance_um | 0 | 1.00 | 1.00 | 100.00 |

Every 30 min the running book is compared with one rebuilt from a fresh snapshot:

| book | refresh_checks | matched | invalidations | snapshot_failures |
|---|---|---|---|---|
| spot_book | 20 | 20 | 1 | 0 |
| um_book | 20 | 20 | 1 | 0 |

Why the book went invalid:

| ts_utc | conn_id | reason |
|---|---|---|
| 2026-12-02T18:54:26.939+00:00 | um_book-20261202T175241Z-1 | connection closed: closed by server |
| 2026-12-02T18:54:26.940+00:00 | spot_book-20261202T175241Z-1 | connection closed: closed by server |

Our book against Binance's own `depth10` snapshots, wherever both carry the same update id (the same instant). On spot every snapshot lines up with a diff event; on the perp the two streams are cut at different update ids, so only some instants coincide. Where they do, the top 10 levels should be identical.

| venue | depth10_snapshots | same_update_id | identical_top10 |
|---|---|---|---|
| binance_spot | 35,930 | 35,930 | 35,930 |
| binance_um | 33,941 | 2,453 | 2,453 |

## 6. Clock

`min_ms` is the smallest `ts_local - ts_exchange` in each 10-minute window on Binance perp quotes: our clock offset plus the minimum network delay. Negative means our clock is behind the exchange.

- Drift: **-71.9 ms per hour**
- Offset at start -668 ms, at end -728 ms
- Sudden jumps (> 100 ms between windows, e.g. Windows correcting the clock): 0

| utc | min_ms | median_ms | step_ms |
|---|---|---|---|
| 2026-12-03 03:00:00 | -667.83 | -653.00 | - |
| 2026-12-03 03:10:00 | -679.68 | -667.20 | -11.85 |
| 2026-12-03 03:20:00 | -691.84 | -677.77 | -12.16 |
| 2026-12-03 03:30:00 | -704.19 | -695.38 | -12.35 |
| 2026-12-03 03:40:00 | -716.15 | -708.52 | -11.96 |
| 2026-12-03 03:50:00 | -728.13 | -712.65 | -11.98 |

## 7. Cross-venue

Per-second mid-price difference against Binance spot (bp).

| venue_vs_binance_spot | seconds | mean_bp | std_bp | p1_bp | p99_bp |
|---|---|---|---|---|---|
| binance_um | 3,600 | -3.90 | 0.40 | -4.87 | -2.87 |
| bybit_linear | 3,591 | -3.76 | 0.46 | -4.75 | -2.54 |
| bybit_spot | 3,508 | 0.27 | 0.41 | -0.62 | 1.16 |

## 8. Liquidations and funding

Liquidations are a **sample**: Binance pushes at most one per symbol per second (the largest).


Liquidations:

| symbol | side | events | notional_usd | largest_usd |
|---|---|---|---|---|
| BTCUSDT | BUY | 3 | 5,883.22 | 5,645.56 |
| BTCUSDT | SELL | 5 | 35,809.83 | 22,631.93 |
| ETHUSDT | BUY | 6 | 18,200.99 | 6,124.45 |
| ETHUSDT | SELL | 5 | 10,707.59 | 8,118.28 |

Funding:

| symbol | rows | min_funding_bp | max_funding_bp | funding_times |
|---|---|---|---|---|
| BTCUSDT | 3,600 | 0.53 | 0.60 | 1 |
| ETHUSDT | 3,600 | 0.42 | 0.59 | 1 |
