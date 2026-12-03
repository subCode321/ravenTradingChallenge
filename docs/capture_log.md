# Capture log

Operational events during the live capture, written down as they happened. The
data-quality report (`python -m research.quality`) measures the gaps; this log says why
they happened. All times UTC.

| When (UTC) | What happened | Effect on data |
|---|---|---|
| 2 Dec 16:52 | First collector run, from a folder inside OneDrive. Stopped after 3 min: OneDrive sync can lock files mid-write. Python 3.12's coarse Windows clock (15.6 ms) found on this run and fixed in code (precise Windows clock). | Those 3 minutes discarded. **Capture starts 2 Dec 16:55:28.** |
| 2 Dec 17:52 | Local order-book process started (`config/book.toml`). | `book` table starts here. |
| 2 Dec 17:56 | Extras process started (`config/extras.toml`): mark price, liquidations, ETHUSDT, Bybit. | Those tables start here. |
| 2 Dec 18:54:20 – 18:54:59 | All three collectors stopped and restarted as background Windows tasks, so a closed terminal or a Windows restart can't stop them. | About 40 s gap in every table (planned). |
| 3 Dec (whole night) | Data-quality check finds the laptop clock running slow, about −72 ms per hour, and about 0.7 s behind Binance by 03:00. Windows only syncs weekly by default. | No leakage: every stream uses the same clock. Receive-time latency is offset by the drift; see the report's clock section. |
| 3 Dec 09:04:00 – 09:08:40 | The capture laptop went to sleep for 4 min 40 s. The collectors resumed on wake and the order books resynced on their own. Power settings then changed so the laptop never sleeps while plugged in. | About 5 min gap in every table (unplanned). |
| 3 Dec ~15:55 | Cause of the drift found: the Windows Time service was not running at all, so nothing corrected the clock. Service started, set to sync every ~15 min from time.windows.com / time.google.com, and forced to resync. | One forward jump in `ts_local` at the resync, of roughly the offset accumulated by then (~1.5 s); the size is measured in the report's clock section. Clock offset is small from here on. |
| 6 Dec 13:30:00 (planned) | End of capture, chosen 3 Dec (DECISIONS.md, entry 2). Collectors switched off at or after this time with `scripts\install_tasks.ps1 -Uninstall` then `scripts\stop_all.ps1`. | Research code ignores anything after 13:30:00. |
