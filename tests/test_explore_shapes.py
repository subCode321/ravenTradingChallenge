"""The curve-vs-line test must find a curve that is there, and not invent one that isn't."""

import numpy as np
import pandas as pd

from research.explore_shapes import out_of_sample


def fake_hour(shape: str, seed: int = 0, n: int = 3600) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    qi = rng.uniform(-1, 1, n)
    size = rng.lognormal(2, 1, n)
    signal = {"line": 0.8 * qi, "curve": 1.5 * qi ** 3}[shape]
    y = signal + rng.normal(0, 1.5, n)
    return pd.DataFrame({"qi": qi, "size": size, "y5": y}, index=np.arange(n))


def test_curve_wins_when_the_truth_is_curved():
    s = out_of_sample(fake_hour("curve"), "y5", 5)
    assert s["curve"] > s["line"]


def test_no_curve_gain_when_the_truth_is_a_line():
    gains = [out_of_sample(fake_hour("line", seed), "y5", 5) for seed in range(10)]
    gains = [g["curve"] - g["line"] for g in gains]
    assert np.median(gains) <= 0.002          # out of sample, extra wiggle doesn't pay
