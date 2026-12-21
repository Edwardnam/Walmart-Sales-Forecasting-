"""Leakage-safe features for a direct h-week-ahead forecast.

Every feature for target week t only uses sales observed at or before t - horizon, so a
model trained on these rows can be used at a forecast origin without peeking ahead.
Holiday flags and calendar fields are known in advance and are used as-of week t.
Macro variables (CPI, fuel, unemployment, temperature) are *not* known for future weeks,
so they are lagged by the horizon too.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MACRO = ["temperature", "fuel_price", "cpi", "unemployment"]


def build_features(df: pd.DataFrame, horizon: int) -> pd.DataFrame:
    if horizon < 1:
        raise ValueError("horizon must be >= 1")
    out = df.copy()
    out["log_sales"] = np.log(out["sales"])
    g = out.groupby("store", sort=False)["log_sales"]

    for k in range(horizon, horizon + 4):
        out[f"lag_{k}"] = g.shift(k)
    shifted = g.shift(horizon)
    by_store = shifted.groupby(out["store"], sort=False)
    out["roll_mean_4"] = by_store.transform(lambda s: s.rolling(4, min_periods=4).mean())
    out["roll_mean_13"] = by_store.transform(lambda s: s.rolling(13, min_periods=13).mean())
    out["roll_std_13"] = by_store.transform(lambda s: s.rolling(13, min_periods=13).std())
    out["lag_52"] = g.shift(52)  # same week last year; NaN in year one, LightGBM handles it
    out["yoy_level"] = out["lag_52"] - g.shift(52 + horizon)  # last year's move over the horizon
    # Seasonal naive, re-levelled by how much the store's recent run-rate has moved vs a year ago
    roll13_ly = out.groupby("store", sort=False)["roll_mean_13"].shift(52)
    out["seasonal_naive_adj"] = out["lag_52"] + (out["roll_mean_13"] - roll13_ly)

    out["week_of_year"] = out["week"].dt.isocalendar().week.astype(int)
    out["month"] = out["week"].dt.month
    for name in ["super_bowl", "labor_day", "thanksgiving", "christmas"]:
        out[f"is_{name}"] = (out["holiday_name"] == name).astype(int)
    hol_weeks = out.loc[out["holiday_name"].isin(["thanksgiving", "christmas"]), "week"].unique()
    out["weeks_to_peak"] = _weeks_to_next(out["week"], np.sort(hol_weeks))

    lagged = out.groupby("store", sort=False)[MACRO].shift(horizon)
    for col in MACRO:
        out[f"{col}_lag"] = lagged[col]

    out["store_cat"] = out["store"].astype("category")
    return out


def _weeks_to_next(weeks: pd.Series, events: np.ndarray) -> np.ndarray:
    """Weeks until the next Thanksgiving/Christmas week (capped at 26)."""
    if len(events) == 0:
        return np.full(len(weeks), 26)
    w = weeks.values.astype("datetime64[D]")
    ev = events.astype("datetime64[D]")
    idx = np.searchsorted(ev, w, side="left")
    res = np.full(len(w), 26.0)
    ok = idx < len(ev)
    res[ok] = (ev[idx[ok]] - w[ok]).astype(int) / 7
    return np.minimum(res, 26)


def feature_columns(horizon: int) -> list[str]:
    return (
        [f"lag_{k}" for k in range(horizon, horizon + 4)]
        + ["roll_mean_4", "roll_mean_13", "roll_std_13"]
        + ["lag_52", "yoy_level", "seasonal_naive_adj"]
        + ["week_of_year", "month", "weeks_to_peak"]
        + ["is_super_bowl", "is_labor_day", "is_thanksgiving", "is_christmas"]
        + [f"{c}_lag" for c in MACRO]
        + ["store_cat"]
    )
