# AI usage

Running log, kept as the week goes (brief §7.2). Short entries: where AI was used, where I chose not to use it, and where it was wrong and I caught it.

## Where I used it

- **Planning (2 Dec).** Talked through the brief with Claude to plan the week and the order of work.
- **Exploration plots (3 Dec).** Claude wrote `research/explore_shapes.py` and the dashboard of plots I used to look at the data, at my request for 5 s and 30 s versions and for checks across many hours rather than one.
- **Collector scaffold (2 Dec).** Claude drafted the collector code (`collector/`) and its tests. I reviewed the design: one connection per Binance route, both timestamps on every record, Parquet part files written atomically, and a per-stream silence watchdog.

## Where I chose not to use it

- **The research question and hypothesis (3 Dec).** I chose the question (§11 idea 11) and wrote the hypothesis from my own reading of the exploration plots: that the link between queue imbalance and the next move is curved and depends on how calm the market is. I picked the extra features (`ts_zscore`, `ts_delta`, the imbalance-per-movement term) and chose to give the models several windows fixed in advance rather than tune one window. Claude helped with structure and wording and explained terms I asked about.
- **End of capture (3 Dec).** I chose to stop the capture at 6 Dec 19:00 IST.

## Where it led me wrong, and how I caught it

- _To fill in when it happens. The brief asks for at least one example._
