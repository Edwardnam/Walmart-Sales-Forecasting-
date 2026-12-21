"""Forecasters: two naive baselines and a global LightGBM model with quantile intervals."""

from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd

LGB_PARAMS = dict(
    n_estimators=600,
    learning_rate=0.03,
    num_leaves=31,
    min_child_samples=20,
    subsample=0.8,
    subsample_freq=1,
    colsample_bytree=0.8,
    reg_lambda=1.0,
    verbose=-1,
)


def naive_last(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    """Every future week equals the store's last observed week."""
    last = train.sort_values("week").groupby("store")["sales"].last()
    return test["store"].map(last).to_numpy()


def seasonal_naive(test: pd.DataFrame) -> np.ndarray:
    """Same week last year (52 weeks back). Strong baseline for retail."""
    return np.exp(test["lag_52"].to_numpy())


class LGBMForecaster:
    """Global model across all stores, trained on log sales.

    Point forecast: LightGBM with L2 loss on all training weeks.
    Interval: conformalized quantile regression (CQR, Romano et al. 2019). Quantile models
    for the 10th/90th percentiles are fit on all but the last `calib_weeks` training weeks;
    their miss on those held-out weeks sets how much to widen the band so that it reaches
    the target coverage instead of the (usually too narrow) raw quantile band.
    """

    def __init__(
        self,
        features: list[str],
        alpha: float = 0.2,
        calib_weeks: int = 8,
        seed: int = 42,
        **params,
    ):
        self.features = features
        self.alpha = alpha
        self.calib_weeks = calib_weeks
        self.params = {**LGB_PARAMS, **params, "random_state": seed}
        self.models: dict[str, lgb.LGBMRegressor] = {}
        self.conformal_margin = 0.0

    def fit(self, train: pd.DataFrame) -> LGBMForecaster:
        X, y = train[self.features], train["log_sales"]
        self.models["point"] = lgb.LGBMRegressor(objective="regression", **self.params).fit(X, y)

        weeks = np.sort(train["week"].unique())
        calib_start = weeks[-self.calib_weeks]
        proper, calib = train[train["week"] < calib_start], train[train["week"] >= calib_start]
        for name, q in [("lo", self.alpha / 2), ("hi", 1 - self.alpha / 2)]:
            m = lgb.LGBMRegressor(objective="quantile", alpha=q, **self.params)
            self.models[name] = m.fit(proper[self.features], proper["log_sales"])
        lo = self.models["lo"].predict(calib[self.features])
        hi = self.models["hi"].predict(calib[self.features])
        y_cal = calib["log_sales"].to_numpy()
        scores = np.maximum(lo - y_cal, y_cal - hi)
        n = len(scores)
        level = min(1.0, np.ceil((n + 1) * (1 - self.alpha)) / n)
        self.conformal_margin = float(np.quantile(scores, level, method="higher"))
        return self

    def predict(self, test: pd.DataFrame) -> pd.DataFrame:
        X = test[self.features]
        point = self.models["point"].predict(X)
        lo = self.models["lo"].predict(X) - self.conformal_margin
        hi = self.models["hi"].predict(X) + self.conformal_margin
        return pd.DataFrame(
            {
                "point": np.exp(point),
                "lo": np.exp(np.minimum(lo, point)),
                "hi": np.exp(np.maximum(hi, point)),
            },
            index=test.index,
        )

    def feature_importance(self) -> pd.Series:
        m = self.models["point"]
        gain = m.booster_.feature_importance(importance_type="gain")
        return pd.Series(gain, index=self.features).sort_values(ascending=False)
