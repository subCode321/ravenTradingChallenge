# Data-quality report

_Generated 2026-12-07 09:36 UTC by `python -m research.quality` from `data` and `logs`._

## 1. Coverage

| table | venue | symbol | rows | first_utc | last_utc | hours | rows_per_s |
|---|---|---|---|---|---|---|---|
| bbo | binance_spot | BTCUSDT | 145,209,029 | 2026-12-02 16:55:29 | 2026-12-06 14:34:46 | 93.65 | 430.69 |
| bbo | binance_spot | ETHUSDT | 93,013,560 | 2026-12-02 17:56:57 | 2026-12-06 14:34:48 | 92.63 | 278.93 |
| bbo | binance_um | BTCUSDT | 397,789,539 | 2026-12-02 16:55:29 | 2026-12-06 14:34:46 | 93.65 | 1,179.84 |
| bbo | binance_um | ETHUSDT | 336,676,341 | 2026-12-02 17:56:57 | 2026-12-06 14:34:48 | 92.63 | 1,009.61 |
| bbo | bybit_linear | BTCUSDT | 18,638,052 | 2026-12-02 17:56:57 | 2026-12-06 14:34:48 | 92.63 | 55.89 |
| bbo | bybit_spot | BTCUSDT | 12,097,544 | 2026-12-02 17:56:57 | 2026-12-06 14:34:48 | 92.63 | 36.28 |
| book | binance_spot | BTCUSDT | 3,333,000 | 2026-12-02 17:52:42 | 2026-12-06 14:34:29 | 92.70 | 9.99 |
| book | binance_um | BTCUSDT | 3,268,139 | 2026-12-02 17:52:42 | 2026-12-06 14:34:29 | 92.70 | 9.79 |
| depth | binance_spot | BTCUSDT | 3,367,387 | 2026-12-02 16:55:29 | 2026-12-06 14:34:46 | 93.65 | 9.99 |
| depth | binance_spot | ETHUSDT | 3,323,504 | 2026-12-02 17:56:57 | 2026-12-06 14:34:48 | 92.63 | 9.97 |
| depth | binance_um | BTCUSDT | 3,274,218 | 2026-12-02 16:55:29 | 2026-12-06 14:34:46 | 93.65 | 9.71 |
| depth | binance_um | ETHUSDT | 3,240,382 | 2026-12-02 17:56:57 | 2026-12-06 14:34:48 | 92.63 | 9.72 |
| liquidations | binance_um | BTCUSDT | 20,674 | 2026-12-02 17:58:03 | 2026-12-06 14:34:05 | 92.60 | 0.06 |
| liquidations | binance_um | ETHUSDT | 12,414 | 2026-12-02 18:06:36 | 2026-12-06 14:32:34 | 92.43 | 0.04 |
| mark | binance_um | BTCUSDT | 333,194 | 2026-12-02 17:56:58 | 2026-12-06 14:34:48 | 92.63 | 1.00 |
| mark | binance_um | ETHUSDT | 333,194 | 2026-12-02 17:56:58 | 2026-12-06 14:34:48 | 92.63 | 1.00 |
| trades | binance_spot | BTCUSDT | 15,593,515 | 2026-12-02 16:55:31 | 2026-12-06 14:34:46 | 93.65 | 46.25 |
| trades | binance_spot | ETHUSDT | 8,596,944 | 2026-12-02 17:56:57 | 2026-12-06 14:34:47 | 92.63 | 25.78 |
| trades | binance_um | BTCUSDT | 39,637,592 | 2026-12-02 16:55:29 | 2026-12-06 14:34:46 | 93.65 | 117.56 |
| trades | binance_um | ETHUSDT | 18,642,108 | 2026-12-02 17:56:57 | 2026-12-06 14:34:48 | 92.63 | 55.90 |
| trades_bybit | bybit_linear | BTCUSDT | 42,806,511 | 2026-12-02 17:56:57 | 2026-12-06 14:34:47 | 92.63 | 128.37 |
| trades_bybit | bybit_spot | BTCUSDT | 8,527,976 | 2026-12-02 17:56:57 | 2026-12-06 14:34:47 | 92.63 | 25.57 |

## 2. Collector sessions

Process starts and stops, unexpected disconnects (with the reason the collector logged), planned 23 h rotations and failed subscriptions.

| ts_utc | process | event | conn_id | connection | reason | messages |
|---|---|---|---|---|---|---|
| 2026-12-02T16:55:28.889+00:00 | main | started | - | - | - | - |
| 2026-12-02T17:52:41.658+00:00 | book | started | - | - | - | - |
| 2026-12-02T17:56:56.443+00:00 | extras | started | - | - | - | - |
| 2026-12-02T18:54:20.871+00:00 | main | stopped | - | - | - | - |
| 2026-12-02T18:54:26.938+00:00 | book | stopped | - | - | - | - |
| 2026-12-02T18:54:33.526+00:00 | extras | stopped | - | - | - | - |
| 2026-12-02T18:54:59.896+00:00 | extras | started | - | - | - | - |
| 2026-12-02T18:54:59.896+00:00 | book | started | - | - | - | - |
| 2026-12-02T18:54:59.904+00:00 | main | started | - | - | - | - |
| 2026-12-03T08:36:10.087+00:00 | extras | disconnected | eth_um_public-20261202T185459Z-1 | eth_um_public | ConnectionClosedError: no close frame received or sent | 34,182,692.00 |
| 2026-12-03T08:36:22.017+00:00 | main | disconnected | um_public-20261202T185459Z-1 | um_public | ConnectionClosedError: no close frame received or sent | 40,380,452.00 |
| 2026-12-03T09:08:40.531+00:00 | book | disconnected | um_book-20261202T185459Z-1 | um_book | ConnectionClosedError: sent 1000 (OK); no close frame received | 499,431.00 |
| 2026-12-03T09:08:42.756+00:00 | book | disconnected | spot_book-20261202T185459Z-1 | spot_book | ConnectionClosedError: sent 1000 (OK); no close frame received | 508,791.00 |
| 2026-12-03T09:08:43.388+00:00 | main | disconnected | um_market-20261202T185459Z-1 | um_market | ConnectionClosedError: sent 1000 (OK); no close frame received | 1,944,563.00 |
| 2026-12-03T09:08:43.413+00:00 | main | disconnected | spot-20261202T185459Z-1 | spot | ConnectionClosedError: sent 1000 (OK); no close frame received | 16,107,153.00 |
| 2026-12-03T09:08:43.424+00:00 | main | disconnected | um_public-20261203T083622Z-2 | um_public | ConnectionClosedError: sent 1000 (OK); no close frame received | 2,375,301.00 |
| 2026-12-03T09:08:43.689+00:00 | extras | disconnected | eth_spot-20261202T185459Z-1 | eth_spot | ConnectionClosedError: sent 1000 (OK); no close frame received | 9,712,025.00 |
| 2026-12-03T09:08:43.695+00:00 | extras | disconnected | eth_um_public-20261203T083611Z-2 | eth_um_public | ConnectionClosedError: sent 1000 (OK); no close frame received | 1,889,738.00 |
| 2026-12-03T09:08:43.695+00:00 | extras | disconnected | um_market_extras-20261202T185459Z-1 | um_market_extras | ConnectionClosedError: sent 1000 (OK); no close frame received | 1,251,013.00 |
| 2026-12-03T09:08:44.541+00:00 | extras | disconnected | bybit_linear-20261202T185459Z-1 | bybit_linear | ConnectionClosedError: sent 1000 (OK); no close frame received | 2,604,374.00 |
| 2026-12-03T09:08:44.679+00:00 | extras | disconnected | bybit_spot-20261202T185459Z-1 | bybit_spot | stream orderbook.1.BTCUSDT went silent for 276s | 1,272,314.00 |
| 2026-12-03T14:41:14.018+00:00 | main | disconnected | um_public-20261203T090844Z-3 | um_public | ConnectionClosedError: no close frame received or sent | 38,935,984.00 |
| 2026-12-03T14:41:15.046+00:00 | extras | disconnected | eth_um_public-20261203T090844Z-3 | eth_um_public | ConnectionClosedError: no close frame received or sent | 37,355,742.00 |
| 2026-12-04T08:08:49.457+00:00 | extras | rotated | - | - | - | - |
| 2026-12-04T08:08:49.588+00:00 | extras | rotated | - | - | - | - |
| 2026-12-04T08:08:51.908+00:00 | book | rotated | - | - | - | - |
| 2026-12-04T08:08:52.862+00:00 | book | rotated | - | - | - | - |
| 2026-12-04T08:08:53.106+00:00 | main | rotated | - | - | - | - |
| 2026-12-04T08:08:53.228+00:00 | main | rotated | - | - | - | - |
| 2026-12-04T08:08:53.538+00:00 | extras | rotated | - | - | - | - |
| 2026-12-04T08:08:54.101+00:00 | extras | rotated | - | - | - | - |
| 2026-12-04T13:41:24.541+00:00 | main | rotated | - | - | - | - |
| 2026-12-04T13:41:25.567+00:00 | extras | rotated | - | - | - | - |
| 2026-12-04T15:17:23.535+00:00 | main | disconnected | um_public-20261204T134118Z-5 | um_public | ConnectionClosedError: no close frame received or sent | 9,877,729.00 |
| 2026-12-04T15:17:26.777+00:00 | extras | disconnected | eth_um_public-20261204T134119Z-5 | eth_um_public | ConnectionClosedError: no close frame received or sent | 8,897,599.00 |
| 2026-12-04T15:20:18.824+00:00 | extras | disconnected | eth_um_public-20261204T151727Z-6 | eth_um_public | ConnectionClosedError: no close frame received or sent | 234,670.00 |
| 2026-12-04T18:11:27.095+00:00 | main | disconnected | um_public-20261204T151724Z-6 | um_public | ConnectionClosedError: no close frame received or sent | 13,740,140.00 |
| 2026-12-04T18:11:27.696+00:00 | extras | disconnected | eth_um_public-20261204T152019Z-7 | eth_um_public | ConnectionClosedError: no close frame received or sent | 10,936,512.00 |
| 2026-12-04T18:12:10.757+00:00 | main | disconnected | um_public-20261204T181128Z-7 | um_public | ConnectionClosedError: no close frame received or sent | 47,022.00 |
| 2026-12-04T18:12:27.018+00:00 | extras | disconnected | eth_um_public-20261204T181128Z-8 | eth_um_public | ConnectionClosedError: no close frame received or sent | 66,825.00 |
| 2026-12-04T18:12:44.538+00:00 | main | disconnected | um_public-20261204T181211Z-8 | um_public | ConnectionClosedError: no close frame received or sent | 41,129.00 |
| 2026-12-04T18:13:04.583+00:00 | main | disconnected | um_public-20261204T181245Z-9 | um_public | ConnectionClosedError: no close frame received or sent | 25,717.00 |
| 2026-12-04T18:17:42.775+00:00 | main | disconnected | um_public-20261204T181305Z-10 | um_public | ConnectionClosedError: no close frame received or sent | 519,442.00 |
| 2026-12-04T21:10:11.200+00:00 | extras | disconnected | bybit_linear-20261204T080848Z-3 | bybit_linear | ConnectionClosedError: no close frame received or sent | 4,795,663.00 |
| 2026-12-04T22:11:44.792+00:00 | extras | disconnected | bybit_spot-20261204T080848Z-3 | bybit_spot | ConnectionClosedError: no close frame received or sent | 2,540,482.00 |
| 2026-12-05T07:08:59.481+00:00 | book | rotated | - | - | - | - |
| 2026-12-05T07:09:00.314+00:00 | main | rotated | - | - | - | - |
| 2026-12-05T07:09:00.485+00:00 | book | rotated | - | - | - | - |
| 2026-12-05T07:09:00.640+00:00 | main | rotated | - | - | - | - |
| 2026-12-05T07:09:01.768+00:00 | extras | rotated | - | - | - | - |
| 2026-12-05T07:09:02.002+00:00 | extras | rotated | - | - | - | - |
| 2026-12-05T17:12:35.467+00:00 | extras | rotated | - | - | - | - |
| 2026-12-05T17:17:51.238+00:00 | main | rotated | - | - | - | - |
| 2026-12-05T20:10:14.960+00:00 | extras | rotated | - | - | - | - |
| 2026-12-05T21:11:03.428+00:00 | extras | disconnected | bybit_spot-20261204T221145Z-4 | bybit_spot | ConnectionClosedError: no close frame received or sent | 5,451,172.00 |
| 2026-12-05T21:11:24.101+00:00 | extras | disconnected | bybit_linear-20261205T201013Z-5 | bybit_linear | ConnectionClosedError: no close frame received or sent | 224,529.00 |
| 2026-12-05T23:27:08.795+00:00 | extras | disconnected | bybit_linear-20261205T211125Z-6 | bybit_linear | ConnectionClosedError: no close frame received or sent | 515,918.00 |
| 2026-12-05T23:27:25.559+00:00 | extras | disconnected | bybit_spot-20261205T211104Z-5 | bybit_spot | ConnectionClosedError: no close frame received or sent | 268,424.00 |
| 2026-12-06T06:09:07.307+00:00 | book | rotated | - | - | - | - |
| 2026-12-06T06:09:07.850+00:00 | main | rotated | - | - | - | - |
| 2026-12-06T06:09:08.298+00:00 | main | rotated | - | - | - | - |
| 2026-12-06T06:09:08.325+00:00 | book | rotated | - | - | - | - |
| 2026-12-06T06:09:09.386+00:00 | extras | rotated | - | - | - | - |
| 2026-12-06T06:09:10.074+00:00 | extras | rotated | - | - | - | - |
| 2026-12-06T11:02:24.648+00:00 | main | disconnected | um_public-20261205T171745Z-12 | um_public | ConnectionClosedError: no close frame received or sent | 55,320,328.00 |
| 2026-12-06T12:19:03.314+00:00 | main | disconnected | um_public-20261206T110225Z-13 | um_public | ConnectionClosedError: no close frame received or sent | 3,736,454.00 |
| 2026-12-06T12:19:14.633+00:00 | extras | disconnected | eth_um_public-20261205T171229Z-10 | eth_um_public | ConnectionClosedError: no close frame received or sent | 45,997,769.00 |
| 2026-12-06T12:19:29.282+00:00 | main | disconnected | um_public-20261206T121904Z-14 | um_public | ConnectionClosedError: no close frame received or sent | 38,467.00 |
| 2026-12-06T12:19:58.006+00:00 | extras | disconnected | eth_um_public-20261206T121915Z-11 | eth_um_public | ConnectionClosedError: no close frame received or sent | 42,419.00 |
| 2026-12-06T12:29:06.931+00:00 | main | disconnected | um_public-20261206T121930Z-15 | um_public | ConnectionClosedError: no close frame received or sent | 540,924.00 |
| 2026-12-06T12:29:23.569+00:00 | extras | disconnected | eth_um_public-20261206T121959Z-12 | eth_um_public | ConnectionClosedError: no close frame received or sent | 420,654.00 |
| 2026-12-06T12:29:32.124+00:00 | main | disconnected | um_public-20261206T122907Z-16 | um_public | ConnectionClosedError: no close frame received or sent | 45,191.00 |
| 2026-12-06T12:32:03.879+00:00 | main | disconnected | um_public-20261206T122933Z-17 | um_public | ConnectionClosedError: no close frame received or sent | 329,143.00 |

Process restarts by the Windows wrapper (`logs/restarts.log`): none.

## 3. Gaps

Streams that should never fall silent. A gap is a silence longer than the stream's normal maximum (`normal_silence_s`); `silent_s_total` counts every second with no message at all, including normal ones.

| stream | span_h | normal_silence_s | abnormal_gaps | longest_gap_s | silent_s_total | coverage_pct |
|---|---|---|---|---|---|---|
| spot BTC bbo | 93.66 | 1 | 4 | 277 | 349 | 99.90 |
| perp BTC bbo | 93.66 | 1 | 9 | 277 | 370 | 99.89 |
| spot BTC depth10 | 93.66 | 1 | 6 | 278 | 366 | 99.89 |
| perp BTC depth10 | 93.66 | 1 | 21 | 277 | 450 | 99.87 |
| spot BTC local book (valid) | 92.70 | 1 | 7 | 275 | 337 | 99.90 |
| perp BTC local book (valid) | 92.70 | 1 | 6 | 276 | 342 | 99.90 |
| perp BTC mark price | 92.63 | 1 | 10 | 278 | 2,239 | 99.33 |
| spot ETH bbo | 92.63 | 1 | 5 | 277 | 346 | 99.90 |
| perp ETH bbo | 92.63 | 1 | 8 | 278 | 358 | 99.89 |
| Bybit spot BTC bbo | 92.63 | 3 | 6 | 275 | 1,514 | 99.55 |
| Bybit perp BTC bbo | 92.63 | 3 | 5 | 275 | 460 | 99.86 |

Longest gaps, spot BTC bbo:

| from_utc | to_utc | silent_s |
|---|---|---|
| 2026-12-03 09:04:05 | 2026-12-03 09:08:42 | 277 |
| 2026-12-02 18:54:21 | 2026-12-02 18:55:00 | 39 |
| 2026-12-03 22:32:16 | 2026-12-03 22:32:21 | 5 |
| 2026-12-04 13:15:20 | 2026-12-04 13:15:22 | 2 |

Longest gaps, perp BTC bbo:

| from_utc | to_utc | silent_s |
|---|---|---|
| 2026-12-03 09:04:05 | 2026-12-03 09:08:42 | 277 |
| 2026-12-02 18:54:21 | 2026-12-02 18:55:00 | 39 |
| 2026-12-03 22:32:19 | 2026-12-03 22:32:22 | 3 |
| 2026-12-03 22:32:16 | 2026-12-03 22:32:18 | 2 |
| 2026-12-03 22:33:55 | 2026-12-03 22:33:57 | 2 |
| 2026-12-04 13:15:20 | 2026-12-04 13:15:22 | 2 |
| 2026-12-05 05:08:57 | 2026-12-05 05:08:59 | 2 |
| 2026-12-05 05:09:00 | 2026-12-05 05:09:02 | 2 |
| 2026-12-06 11:02:14 | 2026-12-06 11:02:16 | 2 |

Longest gaps, spot BTC depth10:

| from_utc | to_utc | silent_s |
|---|---|---|
| 2026-12-03 09:04:04 | 2026-12-03 09:08:42 | 278 |
| 2026-12-02 18:54:21 | 2026-12-02 18:55:00 | 39 |
| 2026-12-03 22:32:16 | 2026-12-03 22:32:21 | 5 |
| 2026-12-04 17:33:27 | 2026-12-04 17:33:29 | 2 |
| 2026-12-06 05:03:43 | 2026-12-06 05:03:45 | 2 |
| 2026-12-06 11:00:37 | 2026-12-06 11:00:39 | 2 |

Longest gaps, perp BTC depth10:

| from_utc | to_utc | silent_s |
|---|---|---|
| 2026-12-03 09:04:05 | 2026-12-03 09:08:42 | 277 |
| 2026-12-02 18:54:21 | 2026-12-02 18:55:00 | 39 |
| 2026-12-05 05:27:02 | 2026-12-05 05:27:10 | 8 |
| 2026-12-06 11:02:12 | 2026-12-06 11:02:18 | 6 |
| 2026-12-03 22:32:19 | 2026-12-03 22:32:22 | 3 |
| 2026-12-05 05:26:23 | 2026-12-05 05:26:26 | 3 |
| 2026-12-06 03:53:31 | 2026-12-06 03:53:34 | 3 |
| 2026-12-05 05:26:18 | 2026-12-05 05:26:21 | 3 |
| 2026-12-03 07:51:25 | 2026-12-03 07:51:27 | 2 |
| 2026-12-03 14:41:14 | 2026-12-03 14:41:16 | 2 |

Longest gaps, spot BTC local book (valid):

| from_utc | to_utc | silent_s |
|---|---|---|
| 2026-12-03 09:04:05 | 2026-12-03 09:08:40 | 275 |
| 2026-12-02 18:54:27 | 2026-12-02 18:55:00 | 33 |
| 2026-12-03 22:32:16 | 2026-12-03 22:32:22 | 6 |
| 2026-12-05 05:26:23 | 2026-12-05 05:26:26 | 3 |
| 2026-12-03 09:08:43 | 2026-12-03 09:08:45 | 2 |
| 2026-12-03 22:33:55 | 2026-12-03 22:33:57 | 2 |
| 2026-12-04 13:15:20 | 2026-12-04 13:15:22 | 2 |

Longest gaps, perp BTC local book (valid):

| from_utc | to_utc | silent_s |
|---|---|---|
| 2026-12-03 09:04:04 | 2026-12-03 09:08:40 | 276 |
| 2026-12-02 18:54:27 | 2026-12-02 18:55:00 | 33 |
| 2026-12-03 22:32:16 | 2026-12-03 22:32:20 | 4 |
| 2026-12-03 09:08:41 | 2026-12-03 09:08:43 | 2 |
| 2026-12-04 13:15:20 | 2026-12-04 13:15:22 | 2 |
| 2026-12-06 11:02:14 | 2026-12-06 11:02:16 | 2 |

Longest gaps, perp BTC mark price:

| from_utc | to_utc | silent_s |
|---|---|---|
| 2026-12-03 09:04:04 | 2026-12-03 09:08:42 | 278 |
| 2026-12-02 18:54:33 | 2026-12-02 18:55:00 | 27 |
| 2026-12-03 22:32:16 | 2026-12-03 22:32:22 | 6 |
| 2026-12-06 03:53:31 | 2026-12-06 03:53:34 | 3 |
| 2026-12-03 22:33:55 | 2026-12-03 22:33:57 | 2 |
| 2026-12-03 15:54:50 | 2026-12-03 15:54:52 | 2 |
| 2026-12-03 22:34:03 | 2026-12-03 22:34:05 | 2 |
| 2026-12-04 13:15:20 | 2026-12-04 13:15:22 | 2 |
| 2026-12-04 14:04:12 | 2026-12-04 14:04:14 | 2 |
| 2026-12-04 14:33:02 | 2026-12-04 14:33:04 | 2 |

Longest gaps, spot ETH bbo:

| from_utc | to_utc | silent_s |
|---|---|---|
| 2026-12-03 09:04:05 | 2026-12-03 09:08:42 | 277 |
| 2026-12-02 18:54:33 | 2026-12-02 18:55:00 | 27 |
| 2026-12-03 22:32:16 | 2026-12-03 22:32:22 | 6 |
| 2026-12-03 22:33:55 | 2026-12-03 22:33:57 | 2 |
| 2026-12-04 13:15:20 | 2026-12-04 13:15:22 | 2 |

Longest gaps, perp ETH bbo:

| from_utc | to_utc | silent_s |
|---|---|---|
| 2026-12-03 09:04:04 | 2026-12-03 09:08:42 | 278 |
| 2026-12-02 18:54:34 | 2026-12-02 18:55:00 | 26 |
| 2026-12-03 22:32:16 | 2026-12-03 22:32:21 | 5 |
| 2026-12-03 22:33:55 | 2026-12-03 22:33:57 | 2 |
| 2026-12-04 13:15:20 | 2026-12-04 13:15:22 | 2 |
| 2026-12-04 14:04:12 | 2026-12-04 14:04:14 | 2 |
| 2026-12-04 17:22:44 | 2026-12-04 17:22:46 | 2 |
| 2026-12-05 05:32:48 | 2026-12-05 05:32:50 | 2 |

Longest gaps, Bybit spot BTC bbo:

| from_utc | to_utc | silent_s |
|---|---|---|
| 2026-12-03 09:04:04 | 2026-12-03 09:08:39 | 275 |
| 2026-12-02 18:54:34 | 2026-12-02 18:55:00 | 26 |
| 2026-12-05 23:27:19 | 2026-12-05 23:27:27 | 8 |
| 2026-12-03 22:32:16 | 2026-12-03 22:32:22 | 6 |
| 2026-12-02 22:52:30 | 2026-12-02 22:52:34 | 4 |
| 2026-12-03 07:52:38 | 2026-12-03 07:52:42 | 4 |

Longest gaps, Bybit perp BTC bbo:

| from_utc | to_utc | silent_s |
|---|---|---|
| 2026-12-03 09:04:04 | 2026-12-03 09:08:39 | 275 |
| 2026-12-02 18:54:34 | 2026-12-02 18:55:00 | 26 |
| 2026-12-05 21:11:06 | 2026-12-05 21:11:25 | 19 |
| 2026-12-03 22:32:16 | 2026-12-03 22:32:21 | 5 |
| 2026-12-04 21:10:08 | 2026-12-04 21:10:13 | 5 |

## 4. Duplicates and missing trades

Duplicates are expected where two connections overlap (planned rotation) and in Bybit's level-1 book, which re-sends an unchanged snapshot (same update id) after 3 s. Both are dropped by id downstream.

| table | venue | symbol | rows | duplicate_rows |
|---|---|---|---|---|
| bbo | binance_spot | BTCUSDT | 145,209,029 | 402 |
| bbo | binance_spot | ETHUSDT | 93,013,560 | 282 |
| bbo | binance_um | BTCUSDT | 397,789,539 | 994 |
| bbo | binance_um | ETHUSDT | 336,676,341 | 2,524 |
| bbo | bybit_linear | BTCUSDT | 18,638,052 | 23 |
| bbo | bybit_spot | BTCUSDT | 12,097,544 | 5,036 |
| book | binance_spot | BTCUSDT | 3,332,999 | 11 |
| book | binance_um | BTCUSDT | 3,268,138 | 10 |
| depth | binance_spot | BTCUSDT | 3,367,387 | 12 |
| depth | binance_spot | ETHUSDT | 3,323,504 | 19 |
| depth | binance_um | BTCUSDT | 3,274,218 | 8 |
| depth | binance_um | ETHUSDT | 3,240,382 | 9 |
| trades | binance_spot | BTCUSDT | 15,593,515 | 51 |
| trades | binance_spot | ETHUSDT | 8,596,944 | 29 |
| trades | binance_um | BTCUSDT | 39,637,592 | 12 |
| trades | binance_um | ETHUSDT | 18,642,108 | 31 |
| trades_bybit | bybit_linear | BTCUSDT | 42,806,511 | 154 |
| trades_bybit | bybit_spot | BTCUSDT | 8,527,976 | 63 |

Binance aggregate-trade ids are consecutive, so `missing` is the exact number of aggregate trades we never received.

| venue | symbol | received | expected | missing | received_pct |
|---|---|---|---|---|---|
| binance_spot | BTCUSDT | 15,593,464 | 15,615,244 | 21,780 | 99.86 |
| binance_spot | ETHUSDT | 8,596,915 | 8,614,292 | 17,377 | 99.80 |
| binance_um | BTCUSDT | 39,637,580 | 39,683,306 | 45,726 | 99.88 |
| binance_um | ETHUSDT | 18,642,077 | 18,679,333 | 37,256 | 99.80 |

Largest holes:

| venue | symbol | after_utc | resumed_utc | missing_ids |
|---|---|---|---|---|
| binance_um | BTCUSDT | 2026-12-03 09:08:43 | 2026-12-03 09:08:45 | 45,328 |
| binance_um | ETHUSDT | 2026-12-03 09:08:43 | 2026-12-03 09:08:45 | 37,082 |
| binance_spot | BTCUSDT | 2026-12-03 09:08:43 | 2026-12-03 09:08:45 | 21,589 |
| binance_spot | ETHUSDT | 2026-12-03 09:08:43 | 2026-12-03 09:08:45 | 17,253 |
| binance_um | BTCUSDT | 2026-12-02 18:54:20 | 2026-12-02 18:55:00 | 398 |
| binance_spot | BTCUSDT | 2026-12-02 18:54:20 | 2026-12-02 18:55:00 | 191 |
| binance_um | ETHUSDT | 2026-12-02 18:54:31 | 2026-12-02 18:55:00 | 174 |
| binance_spot | ETHUSDT | 2026-12-02 18:54:32 | 2026-12-02 18:55:01 | 124 |

## 5. Book sanity

Top-of-book quotes: crossed (bid > ask), locked (bid = ask), non-positive prices or sizes.

| venue | symbol | rows | crossed | locked | non_positive | median_spread_usd | mean_spread_bp |
|---|---|---|---|---|---|---|---|
| binance_spot | BTCUSDT | 145,209,029 | 0 | 0 | 0 | 0.01 | 0.12 |
| binance_spot | ETHUSDT | 93,013,560 | 0 | 0 | 0 | 0.01 | 0.16 |
| binance_um | BTCUSDT | 397,789,539 | 0 | 0 | 0 | 0.10 | 0.06 |
| binance_um | ETHUSDT | 336,676,341 | 0 | 0 | 0 | 0.01 | 0.09 |
| bybit_linear | BTCUSDT | 18,638,052 | 0 | 0 | 0 | 0.10 | 0.03 |
| bybit_spot | BTCUSDT | 12,097,544 | 0 | 0 | 0 | 0.10 | 0.14 |

Local order book: share of time the book was valid.

| venue | invalid_marks | valid_hours | span_hours | valid_pct |
|---|---|---|---|---|
| binance_spot | 1 | 92.61 | 92.70 | 99.91 |
| binance_um | 1 | 92.61 | 92.70 | 99.91 |

Every 30 min the running book is compared with one rebuilt from a fresh snapshot:

| book | refresh_checks | matched | invalidations | snapshot_failures |
|---|---|---|---|---|
| spot_book | 181 | 180 | 2 | 0 |
| um_book | 181 | 181 | 2 | 0 |

Why the book went invalid:

| ts_utc | conn_id | reason |
|---|---|---|
| 2026-12-02T18:54:26.939+00:00 | um_book-20261202T175241Z-1 | connection closed: closed by server |
| 2026-12-02T18:54:26.940+00:00 | spot_book-20261202T175241Z-1 | connection closed: closed by server |
| 2026-12-03T09:08:40.529+00:00 | um_book-20261202T185459Z-1 | connection closed: stream btcusdt@depth@100ms went silent for 276s |
| 2026-12-03T09:08:42.755+00:00 | spot_book-20261202T185459Z-1 | connection closed: stream btcusdt@depth@100ms went silent for 275s |

Our book against Binance's own `depth10` snapshots, wherever both carry the same update id (the same instant). On spot every snapshot lines up with a diff event; on the perp the two streams are cut at different update ids, so only some instants coincide. Where they do, the top 10 levels should be identical.

| venue | depth10_snapshots | same_update_id | identical_top10 |
|---|---|---|---|
| binance_spot | 3,364,699 | 3,332,915 | 3,331,389 |
| binance_um | 3,271,592 | 233,758 | 233,758 |

## 6. Clock

`min_ms` is the smallest `ts_local - ts_exchange` in each 10-minute window on Binance perp quotes: our clock offset plus the minimum network delay. Negative means our clock is behind the exchange.

- Drift: **-3.4 ms per hour**
- Offset at start +62 ms, at end +12 ms
- Sudden jumps (> 100 ms between windows, e.g. Windows correcting the clock): 4

| utc | min_ms | median_ms | step_ms |
|---|---|---|---|
| 2026-12-03 09:00:00 | -1,251.61 | -1,088.03 | -161.16 |
| 2026-12-03 16:00:00 | 56.13 | 74.10 | 1,809.68 |
| 2026-12-04 23:10:00 | 55,250.94 | 91,668.38 | 55,236.91 |
| 2026-12-04 23:20:00 | 16.21 | 470.23 | -55,234.73 |

| utc | min_ms | median_ms | step_ms |
|---|---|---|---|
| 2026-12-02 16:50:00 | 62.19 | 74.41 | - |
| 2026-12-02 17:50:00 | -13.29 | -0.31 | -12.79 |
| 2026-12-02 18:50:00 | -87.20 | -73.62 | -11.91 |
| 2026-12-02 19:50:00 | -159.43 | -146.88 | -11.85 |
| 2026-12-02 20:50:00 | -231.00 | -217.21 | -11.78 |
| 2026-12-02 21:50:00 | -299.49 | -287.15 | -8.32 |
| 2026-12-02 22:50:00 | -367.26 | -355.64 | -11.66 |
| 2026-12-02 23:50:00 | -439.10 | -425.07 | -12.13 |
| 2026-12-03 00:50:00 | -511.69 | -499.42 | -10.73 |
| 2026-12-03 01:50:00 | -583.20 | -570.25 | -11.86 |
| 2026-12-03 02:50:00 | -655.76 | -640.90 | -12.01 |
| 2026-12-03 03:50:00 | -728.13 | -712.64 | -11.98 |
| 2026-12-03 04:50:00 | -807.14 | -792.16 | -12.13 |
| 2026-12-03 05:50:00 | -883.03 | -864.07 | -12.76 |
| 2026-12-03 06:50:00 | -959.27 | -938.84 | -12.45 |
| 2026-12-03 07:50:00 | -1,031.33 | -1,013.62 | -11.92 |
| 2026-12-03 08:50:00 | -1,090.45 | -1,076.64 | -11.96 |
| 2026-12-03 09:50:00 | -1,312.74 | 18,417.03 | -12.57 |
| 2026-12-03 10:50:00 | -1,387.97 | -1,371.66 | -12.64 |
| 2026-12-03 11:50:00 | -1,464.53 | -1,449.09 | -13.06 |
| 2026-12-03 12:50:00 | -1,540.97 | -1,525.52 | -12.37 |
| 2026-12-03 13:50:00 | -1,615.38 | -1,600.02 | -12.24 |
| 2026-12-03 14:50:00 | -1,685.28 | -1,667.07 | -12.43 |
| 2026-12-03 15:50:00 | -1,753.54 | -1,383.53 | -6.22 |
| 2026-12-03 16:50:00 | 20.30 | 32.95 | -4.80 |
| 2026-12-03 17:50:00 | 7.98 | 15.34 | -0.71 |
| 2026-12-03 18:50:00 | 0.72 | 10.23 | 0.58 |
| 2026-12-03 19:50:00 | -1.22 | 8.95 | 1.52 |
| 2026-12-03 20:50:00 | 2.71 | 13.44 | 1.61 |
| 2026-12-03 21:50:00 | 0.88 | 7.10 | 0.48 |
| 2026-12-03 22:50:00 | -0.62 | 6.14 | -0.10 |
| 2026-12-03 23:50:00 | 0.17 | 5.33 | -0.96 |
| 2026-12-04 00:50:00 | 0.45 | 8.27 | 1.22 |
| 2026-12-04 01:50:00 | 5.30 | 15.24 | 0.44 |
| 2026-12-04 02:50:00 | 3.37 | 18.30 | -0.07 |
| 2026-12-04 03:50:00 | 1.58 | 13.18 | 1.40 |
| 2026-12-04 04:50:00 | 3.87 | 12.67 | 0.85 |
| 2026-12-04 05:50:00 | 15.65 | 25.00 | -0.23 |
| 2026-12-04 06:50:00 | 11.17 | 16.97 | 0.11 |
| 2026-12-04 07:50:00 | 15.96 | 23.09 | 1.06 |
| 2026-12-04 08:50:00 | 11.32 | 17.35 | -0.45 |
| 2026-12-04 09:50:00 | -0.01 | 6.88 | -0.65 |
| 2026-12-04 10:50:00 | -0.20 | 12.20 | -0.24 |
| 2026-12-04 11:50:00 | -0.46 | 18.63 | -0.98 |
| 2026-12-04 12:50:00 | 2.77 | 16.11 | 2.33 |
| 2026-12-04 13:50:00 | 10.96 | 29.04 | 9.97 |
| 2026-12-04 14:50:00 | 19.06 | 35.70 | 0.91 |
| 2026-12-04 15:50:00 | 26.24 | 41.92 | -0.34 |
| 2026-12-04 16:50:00 | 11.34 | 20.54 | -2.69 |
| 2026-12-04 17:50:00 | 6.79 | 15.30 | 0.37 |
| 2026-12-04 18:50:00 | -4.47 | 6.83 | -0.00 |
| 2026-12-04 19:50:00 | 19.66 | 28.97 | 3.19 |
| 2026-12-04 20:50:00 | 28.56 | 36.90 | 0.04 |
| 2026-12-04 21:50:00 | 14.70 | 22.11 | 0.02 |
| 2026-12-04 22:50:00 | 13.37 | 20.38 | 0.18 |
| 2026-12-04 23:50:00 | 24.70 | 29.71 | 0.14 |
| 2026-12-05 00:50:00 | 15.54 | 23.87 | -0.44 |
| 2026-12-05 01:50:00 | 13.08 | 19.05 | -0.55 |
| 2026-12-05 02:50:00 | 13.09 | 19.57 | 0.38 |
| 2026-12-05 03:50:00 | -4.31 | 3.25 | -2.47 |
| 2026-12-05 04:50:00 | -17.75 | -11.38 | -1.51 |
| 2026-12-05 05:50:00 | -42.39 | -34.74 | -4.34 |
| 2026-12-05 06:50:00 | -53.74 | -45.06 | -2.56 |
| 2026-12-05 07:50:00 | -60.14 | -51.41 | 0.41 |
| 2026-12-05 08:50:00 | -52.24 | -42.29 | 1.64 |
| 2026-12-05 09:50:00 | -50.29 | -34.93 | 0.61 |
| 2026-12-05 10:50:00 | -47.69 | -42.19 | -0.19 |
| 2026-12-05 11:50:00 | -61.52 | -56.14 | -1.26 |
| 2026-12-05 12:50:00 | -59.13 | -39.33 | -6.95 |
| 2026-12-05 13:50:00 | -65.21 | -55.33 | 0.33 |
| 2026-12-05 14:50:00 | -29.88 | -20.64 | 0.01 |
| 2026-12-05 15:50:00 | -15.76 | -3.64 | 1.44 |
| 2026-12-05 16:50:00 | -3.51 | 12.06 | 1.24 |
| 2026-12-05 17:50:00 | 9.83 | 24.66 | 2.00 |
| 2026-12-05 18:50:00 | 15.59 | 21.61 | 9.01 |
| 2026-12-05 19:50:00 | 19.26 | 37.16 | -14.10 |
| 2026-12-05 20:50:00 | 21.52 | 28.70 | -2.09 |
| 2026-12-05 21:50:00 | 23.14 | 29.66 | 0.34 |
| 2026-12-05 22:50:00 | 21.90 | 28.27 | -0.33 |
| 2026-12-05 23:50:00 | 17.96 | 29.15 | -3.32 |
| 2026-12-06 00:50:00 | 18.06 | 24.94 | -0.18 |
| 2026-12-06 01:50:00 | 13.93 | 27.09 | -4.27 |
| 2026-12-06 02:50:00 | 12.86 | 22.19 | 0.26 |
| 2026-12-06 03:50:00 | 16.91 | 26.24 | 0.21 |
| 2026-12-06 04:50:00 | 18.15 | 26.94 | -1.01 |
| 2026-12-06 05:50:00 | 24.31 | 32.31 | 0.94 |
| 2026-12-06 06:50:00 | 20.27 | 34.09 | -3.68 |
| 2026-12-06 07:50:00 | 16.45 | 23.51 | -0.74 |
| 2026-12-06 08:50:00 | 14.96 | 24.54 | 1.69 |
| 2026-12-06 09:50:00 | 20.34 | 28.21 | 0.65 |
| 2026-12-06 10:50:00 | 22.17 | 31.46 | 1.14 |
| 2026-12-06 11:50:00 | 16.30 | 26.68 | -1.50 |
| 2026-12-06 12:50:00 | 13.28 | 32.47 | -0.40 |
| 2026-12-06 13:50:00 | 14.07 | 24.08 | 0.24 |

## 7. Cross-venue

Per-second mid-price difference against Binance spot (bp).

| venue_vs_binance_spot | seconds | mean_bp | std_bp | p1_bp | p99_bp |
|---|---|---|---|---|---|
| binance_um | 336,775 | -4.72 | 8.54 | -9.22 | -0.97 |
| bybit_linear | 332,977 | -5.31 | 1.77 | -9.22 | -2.07 |
| bybit_spot | 331,926 | -0.32 | 1.38 | -3.48 | 2.23 |

## 8. Liquidations and funding

Liquidations are a **sample**: Binance pushes at most one per symbol per second (the largest).


Liquidations:

| symbol | side | events | notional_usd | largest_usd |
|---|---|---|---|---|
| BTCUSDT | BUY | 8,559 | 295,126,559.22 | 8,826,143.89 |
| BTCUSDT | SELL | 12,115 | 1,000,924,523.27 | 52,402,052.26 |
| ETHUSDT | BUY | 4,964 | 106,885,633.16 | 3,348,297.72 |
| ETHUSDT | SELL | 7,450 | 448,582,210.11 | 17,356,925.16 |

Funding:

| symbol | rows | min_funding_bp | max_funding_bp | funding_times |
|---|---|---|---|---|
| BTCUSDT | 333,194 | -0.76 | 1.00 | 12 |
| ETHUSDT | 333,194 | -0.13 | 1.00 | 12 |
