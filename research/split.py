"""Where the data is cut: development period, holdout, and the walk-forward folds.

The dates are fixed in DECISIONS.md, entry 2, before any modelling:

    capture start   2 Dec 2026 16:55:28 UTC
    holdout start   5 Dec 2026 19:00:00 UTC   (final 20% of the capture)
    capture end     6 Dec 2026 13:30:00 UTC

The feature build writes development rows and holdout rows to two separate files. Only
`load_holdout` reads the holdout file, and it refuses unless DECISIONS.md has a heading
containing the word "Freeze" (the final choice of models, written down before scoring).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd


def _utc(s: str) -> int:
    return int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp())


CAPTURE_START_S = _utc("2026-12-02T16:55:28")
HOLDOUT_START_S = _utc("2026-12-05T19:00:00")
CAPTURE_END_S = _utc("2026-12-06T13:30:00")
HORIZONS = (5, 30)
N_FOLDS = 5

DEV_FILE = "features_dev.parquet"
HOLDOUT_FILE = "features_holdout.parquet"


def load_dev(features_dir: str | Path) -> pd.DataFrame:
    return pd.read_parquet(Path(features_dir) / DEV_FILE)


def holdout_unlocked(decisions: str | Path = "DECISIONS.md") -> bool:
    text = Path(decisions).read_text(encoding="utf-8")
    return re.search(r"^#+ .*\bfreeze\b", text, flags=re.IGNORECASE | re.MULTILINE) is not None


def load_holdout(features_dir: str | Path, decisions: str | Path = "DECISIONS.md") -> pd.DataFrame:
    if not holdout_unlocked(decisions):
        raise PermissionError(
            "The holdout is locked. Write the final model choice under a 'Freeze' heading in "
            "DECISIONS.md and commit it first (brief: the holdout is evaluated once, at the end).")
    return pd.read_parquet(Path(features_dir) / HOLDOUT_FILE)


MAX_SEQ_S = 60   # longest look-back of the sequence models (research.deep)


def usable_rows(df: pd.DataFrame, horizon: int, seq_len: int = MAX_SEQ_S) -> pd.DataFrame:
    """Rows every model is scored on: sorted by time, with a target, and with the seq_len
    seconds up to t all present (so sequence models and row models see identical rows)."""
    d = df.sort_values("t").reset_index(drop=True)
    t = d["t"].to_numpy()
    ok = np.zeros(len(t), bool)
    if len(t) >= seq_len:
        ok[seq_len - 1:] = (t[seq_len - 1:] - t[: len(t) - seq_len + 1]) == seq_len - 1
    return d[ok & d[f"y{horizon}"].notna().to_numpy()]


def walk_forward(t: np.ndarray, horizon: int, n_folds: int = N_FOLDS) -> list[tuple[np.ndarray, np.ndarray]]:
    """Expanding-window folds over the development rows, in time order.

    The rows are cut into n_folds + 1 blocks of equal row count. Fold k tests on block k
    (k = 1..n_folds) and trains on every earlier block, minus a purge: a training row is
    dropped if its label window (t, t + horizon] reaches the test block's first second,
    so no training label is computed from test-period prices.
    Returns a list of (train_index, test_index) arrays of positions into t.
    """
    t = np.asarray(t)
    if np.any(np.diff(t) < 0):
        raise ValueError("rows must be sorted by time")
    edges = np.linspace(0, len(t), n_folds + 2).round().astype(int)
    folds = []
    for k in range(1, n_folds + 1):
        test = np.arange(edges[k], edges[k + 1])
        test_start = t[edges[k]]
        train = np.flatnonzero(t[: edges[k]] + horizon < test_start)
        folds.append((train, test))
    return folds
