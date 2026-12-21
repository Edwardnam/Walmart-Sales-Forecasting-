"""Rolling-origin backtest: re-train at each cutoff, forecast the next `horizon` weeks."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from . import metrics
from .features import build_features, feature_columns
from .models import LGBMForecaster, naive_last, seasonal_naive


@dataclass
class BacktestConfig:
    horizon: int = 4
    n_folds: int = 13  # 13 x 4 weeks = the final 52 weeks, so a full holiday season is tested
    seed: int = 42


def cutoffs(weeks: pd.Series, cfg: BacktestConfig) -> list[pd.Timestamp]:
    uniq = weeks.drop_duplicates().sort_values().reset_index(drop=True)
    last = len(uniq) - 1
    idx = [last - cfg.horizon * k for k in range(cfg.n_folds, 0, -1)]
    if idx[0] < 30:
        raise ValueError("not enough history for the requested folds")
    return [uniq[i] for i in idx]


def run_backtest(df: pd.DataFrame, cfg: BacktestConfig | None = None):
    cfg = cfg or BacktestConfig()
    feats = build_features(df, cfg.horizon)
    cols = feature_columns(cfg.horizon)
    usable = feats.dropna(subset=[f"lag_{cfg.horizon + 3}", "roll_mean_13", "roll_std_13"])
    preds, importances = [], []
    for fold, cut in enumerate(cutoffs(df["week"], cfg)):
        train = usable[usable["week"] <= cut]
        end = cut + pd.Timedelta(weeks=cfg.horizon)
        test = feats[(feats["week"] > cut) & (feats["week"] <= end)].copy()
        model = LGBMForecaster(cols, seed=cfg.seed).fit(train)
        p = model.predict(test)
        test["lgbm"] = p["point"]
        test["lgbm_p10"], test["lgbm_p90"] = p["lo"], p["hi"]
        test["seasonal_naive"] = seasonal_naive(test)
        test["ensemble"] = (test["lgbm"] + test["seasonal_naive"]) / 2
        test["naive_last"] = naive_last(df[df["week"] <= cut], test)
        test["fold"], test["cutoff"] = fold, cut
        test["h"] = ((test["week"] - cut).dt.days // 7).astype(int)
        preds.append(test)
        importances.append(model.feature_importance().rename(fold))
    pred = pd.concat(preds, ignore_index=True)
    keep = ["store", "week", "holiday_name", "fold", "cutoff", "h", "sales",
            "naive_last", "seasonal_naive", "lgbm", "ensemble", "lgbm_p10", "lgbm_p90"]
    imp = pd.concat(importances, axis=1).mean(axis=1).sort_values(ascending=False)
    return pred[keep], imp


def summarize(pred: pd.DataFrame) -> dict:
    models = ["naive_last", "seasonal_naive", "lgbm", "ensemble"]
    overall = {m: _scores(pred, m) for m in models}
    holiday = pred[pred["holiday_name"] != "none"]
    by_segment = {
        "holiday_weeks": {m: round(metrics.wape(holiday["sales"], holiday[m]), 4) for m in models},
        "q4_weeks": {
            m: round(metrics.wape(q4["sales"], q4[m]), 4)
            for q4 in [pred[pred["week"].dt.month.isin([11, 12])]]
            for m in models
        },
    }
    store_wape = pred.groupby("store").apply(
        lambda d: metrics.wape(d["sales"], d["lgbm"]), include_groups=False
    )
    total = pred.groupby("week")[["sales", "lgbm", "seasonal_naive", "ensemble"]].sum()
    return {
        "n_forecasts": int(len(pred)),
        "test_window": [str(pred["week"].min().date()), str(pred["week"].max().date())],
        "overall": overall,
        "segments": by_segment,
        "lgbm_conformal_interval_80_coverage": round(
            metrics.coverage(pred["sales"], pred["lgbm_p10"], pred["lgbm_p90"]), 4
        ),
        "lgbm_interval_median_width_pct": round(
            float(((pred["lgbm_p90"] - pred["lgbm_p10"]) / pred["lgbm"]).median()), 4
        ),
        "lgbm_store_wape": {
            "median": round(float(store_wape.median()), 4),
            "worst_store": int(store_wape.idxmax()),
            "worst_wape": round(float(store_wape.max()), 4),
        },
        "chain_total_wape": {
            "lgbm": round(metrics.wape(total["sales"], total["lgbm"]), 4),
            "seasonal_naive": round(metrics.wape(total["sales"], total["seasonal_naive"]), 4),
            "ensemble": round(metrics.wape(total["sales"], total["ensemble"]), 4),
        },
        "lgbm_wape_by_horizon": {
            int(h): round(metrics.wape(d["sales"], d["lgbm"]), 4) for h, d in pred.groupby("h")
        },
    }


def _scores(pred: pd.DataFrame, col: str) -> dict:
    return {
        "wape": round(metrics.wape(pred["sales"], pred[col]), 4),
        "bias": round(metrics.bias(pred["sales"], pred[col]), 4),
        "rmse": round(metrics.rmse(pred["sales"], pred[col]), 0),
    }
