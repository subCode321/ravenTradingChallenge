"""Scores from brief section 5.1, computed the same way for every model and fold.

r2_zero        1 - sum((y - yhat)^2) / sum(y^2): R^2 against predicting no move at all
ic             Pearson correlation of prediction and outcome (information coefficient)
dir_acc        share of correct signs, counting only rows where |y| > theta bp
rmse           root mean squared error, bp
"""

from __future__ import annotations

import numpy as np

THETAS = (0.5, 1.0, 2.0)   # bp; 1.0 is the headline, the others show sensitivity


def r2_zero(y, yhat) -> float:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float(1 - np.sum((y - yhat) ** 2) / np.sum(y ** 2))


def ic(y, yhat) -> float:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    if np.std(yhat) == 0 or np.std(y) == 0:
        return 0.0
    return float(np.corrcoef(y, yhat)[0, 1])


def dir_acc(y, yhat, theta: float = 1.0) -> float:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    m = np.abs(y) > theta
    if not m.any():
        return float("nan")
    return float(np.mean(np.sign(yhat[m]) == np.sign(y[m])))


def rmse(y, yhat) -> float:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float(np.sqrt(np.mean((y - yhat) ** 2)))


def score(y, yhat) -> dict[str, float]:
    out = {"r2_zero": r2_zero(y, yhat), "ic": ic(y, yhat), "rmse": rmse(y, yhat), "n": int(len(y))}
    for th in THETAS:
        out[f"dir_acc_{th:g}bp"] = dir_acc(y, yhat, th)
    return out
