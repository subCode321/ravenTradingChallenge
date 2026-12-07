# Live capture vs Binance archive (aggregate trades)

_Generated 2026-12-07 08:10 UTC by `python -m research.archive_check`._

Exact, id-by-id comparison inside our capture window for each UTC day. `missing` trades happened but were never received live; `unexpected` and `mismatched` should be zero.

| venue | symbol | day | window_from | window_to | archive_trades | received | missing | unexpected | mismatched | received_pct |
|---|---|---|---|---|---|---|---|---|---|---|
| binance_spot | BTCUSDT | 2026-12-02 | 2026-12-02 16:55:31 | 2026-12-02 23:59:58 | 287,142 | 286,951 | 191 | 0 | 0 | 99.93 |
| binance_um | BTCUSDT | 2026-12-02 | 2026-12-02 16:55:29 | 2026-12-02 23:59:59 | 408,878 | 408,480 | 398 | 0 | 0 | 99.90 |
| binance_spot | BTCUSDT | 2026-12-03 | 2026-12-03 00:00:00 | 2026-12-03 23:59:59 | 4,625,735 | 4,604,146 | 21,589 | 0 | 0 | 99.53 |
| binance_um | BTCUSDT | 2026-12-03 | 2026-12-03 00:00:00 | 2026-12-03 23:59:59 | 10,137,009 | 10,091,681 | 45,328 | 0 | 0 | 99.55 |
| binance_spot | BTCUSDT | 2026-12-04 | 2026-12-04 00:00:00 | 2026-12-04 23:59:59 | 4,609,988 | 4,609,988 | 0 | 0 | 0 | 100.00 |
| binance_um | BTCUSDT | 2026-12-04 | 2026-12-04 00:00:00 | 2026-12-04 23:59:59 | 11,792,041 | 11,792,041 | 0 | 0 | 0 | 100.00 |
| binance_spot | BTCUSDT | 2026-12-05 | 2026-12-05 00:00:00 | 2026-12-05 23:59:59 | 4,694,370 | 4,694,370 | 0 | 0 | 0 | 100.00 |
| binance_um | BTCUSDT | 2026-12-05 | 2026-12-05 00:00:00 | 2026-12-05 23:59:59 | 13,486,831 | 13,486,831 | 0 | 0 | 0 | 100.00 |
| binance_spot | BTCUSDT | 2026-12-06 | 2026-12-06 00:00:00 | 2026-12-06 14:34:46 | 1,398,009 | 1,398,009 | 0 | 0 | 0 | 100.00 |
| binance_um | BTCUSDT | 2026-12-06 | 2026-12-06 00:00:00 | 2026-12-06 14:34:46 | 3,858,547 | 3,858,547 | 0 | 0 | 0 | 100.00 |

When we were blind (runs of consecutive missing trades, largest first):

| venue | from_utc | to_utc | trades |
|---|---|---|---|
| binance_spot | 2026-12-02 18:54:23 | 2026-12-02 18:54:58 | 191 |
| binance_um | 2026-12-02 18:54:20 | 2026-12-02 18:55:00 | 398 |
| binance_spot | 2026-12-03 09:04:20 | 2026-12-03 09:08:46 | 21,589 |
| binance_um | 2026-12-03 09:04:22 | 2026-12-03 09:08:46 | 45,328 |
