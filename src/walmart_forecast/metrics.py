"""Forecast accuracy metrics used across the project."""

from __future__ import annotations

import numpy as np


def wape(y, yhat) -> float:
    """Weighted absolute percentage error: sum|e| / sum|y|. Robust to small stores."""
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    if y.size == 0:
        return float("nan")
    return float(np.abs(y - yhat).sum() / np.abs(y).sum())


def bias(y, yhat) -> float:
    """Signed error as a share of actuals. Positive means over-forecasting."""
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float((yhat - y).sum() / np.abs(y).sum())


def rmse(y, yhat) -> float:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float(np.sqrt(np.mean((y - yhat) ** 2)))


def coverage(y, lo, hi) -> float:
    y, lo, hi = (np.asarray(a, float) for a in (y, lo, hi))
    return float(np.mean((y >= lo) & (y <= hi)))
