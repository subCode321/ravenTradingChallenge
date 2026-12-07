# AI usage

Running log, kept as the week goes (brief §7.2). Short entries: where AI was used, where I chose not to use it, and where it was wrong and I caught it.

## Where I used it

- **Planning (2 Dec).** Talked through the brief with Claude to plan the week and the order of work.
- **Exploration plots (3 Dec).** Claude wrote `research/explore_shapes.py` and the dashboard of plots I used to look at the data, at my request for 5 s and 30 s versions and for checks across many hours rather than one.
- **Collector scaffold (2 Dec).** Claude drafted the collector code (`collector/`) and its tests. I reviewed the design: one connection per Binance route, both timestamps on every record, Parquet part files written atomically, and a per-stream silence watchdog.
- **Research code (3–7 Dec).** Claude wrote the feature build, the walk-forward split, ridge, the networks, the reference models, the Colab notebooks and the holdout script (`research/`, `scripts/`, `notebooks/`) with tests, to the rules in DECISIONS.md. I ran everything on my laptop and on Colab and read the results.
- **Experiments I asked for (4–6 Dec).** After the first results I asked for other activation functions, an RNN and a Transformer, higher dropout, returns instead of raw prices, volatility buckets as an input, more past data, and a Transformer decoder that predicts 5–10 s with a learning-rate schedule, batch size 128 and more weight on 5 s. Claude built each one and logged it in DECISIONS.md (entries 3–9) before I ran it.

## Where I chose not to use it

- **The research question and hypothesis (3 Dec).** I chose the question (§11 idea 11) and wrote the hypothesis from my own reading of the exploration plots: that the link between queue imbalance and the next move is curved and depends on how calm the market is. I picked the extra features (`ts_zscore`, `ts_delta`, the imbalance-per-movement term) and chose to give the models several windows fixed in advance rather than tune one window. Claude helped with structure and wording and explained terms I asked about.
- **End of capture (3 Dec).** I chose to stop the capture at 6 Dec 19:00 IST.

## Where it led me wrong, and how I caught it

- **Freezing on too little data (7 Dec).** When Colab had no GPU on deadline day, Claude advised freezing on the development folds from the first ~25 h, which showed the network beating ridge in 5/5 folds. I didn't accept that, got a GPU, and re-ran the core models on the full development data. The answer changed: the network's edge fell to 3/5 folds and failed my rule, and the holdout then confirmed it was gone. Freezing early would have carried an overstated result into the holdout.
- **The multi-horizon Transformer (5 Dec).** The first version Claude wrote scored about 0% R², far below the plain Transformer. I didn't accept it and asked what the training log was showing. The cause was three design mistakes: the weights that combined the 5–10 s predictions were fitted by least squares and came out unstable (−21 and +13), the model was checked only once per epoch so it overfitted before early stopping could act, and the decoder's queries weren't tied to the latest time step. After the fix (fixed weights 6:5:4:3:2:1, checks four times per epoch, anchored queries) it scored 1.83%. The correction is logged in DECISIONS.md entry 7.
- **Colab runs on the wrong file and without a GPU (4 Dec).** A Colab run failed because the runtime was on CPU and Drive still had the old features file without the new return columns. The notebook hadn't checked either. Every notebook now checks for a GPU, the right file and the right columns before it starts.
- **The data-quality report didn't scale (7 Dec).** It worked on the first day of data but ran out of memory on the full three days: first on an exact median, then on counting distinct ids, which filled 23 GB of disk. Claude rewrote the heavy checks to read one hour folder at a time.
- **An idea that didn't work (5 Dec).** Claude suggested training on volatility-scaled targets (idea A). It made every model worse on the development folds, so I dropped it. That result is recorded in DECISIONS.md entry 8, not hidden.
