import numpy as np
import pandas as pd
import pytest

from walmart_forecast import metrics
from walmart_forecast.backtest import BacktestConfig, cutoffs, run_backtest, summarize
from walmart_forecast.data import clean_sales
from walmart_forecast.features import build_features, feature_columns
from walmart_forecast.kpis import run_kpis


def test_clean_sales_parses_and_labels_holidays(raw_sales):
    df = clean_sales(raw_sales)
    assert df["week"].dt.dayofweek.eq(4).all()  # Fridays
    assert set(df.loc[df["holiday"] == 1, "holiday_name"]) == {"thanksgiving"}
    assert df.groupby("store")["week"].is_monotonic_increasing.all()


def test_validate_rejects_duplicates(raw_sales):
    with pytest.raises(ValueError, match="duplicate"):
        clean_sales(pd.concat([raw_sales, raw_sales.head(1)]))


def test_validate_rejects_missing_week(raw_sales):
    dropped = raw_sales[raw_sales["Date"] != raw_sales["Date"].iloc[10]]
    with pytest.raises(ValueError):
        clean_sales(dropped)


@pytest.mark.parametrize("h", [1, 4])
def test_features_do_not_peek_past_horizon(raw_sales, h):
    """Changing sales after week t-h must not change any feature of week t."""
    df = clean_sales(raw_sales)
    t = df["week"].unique()[80]
    base = build_features(df, h)
    poked = df.copy()
    poked.loc[poked["week"] > t - pd.Timedelta(weeks=h), "sales"] *= 10
    poked.loc[poked["week"] > t - pd.Timedelta(weeks=h), ["cpi", "fuel_price"]] *= 10
    after = build_features(poked, h)
    cols = [c for c in feature_columns(h) if c != "store_cat"]
    a = base.loc[base["week"] == t, cols].to_numpy(float)
    b = after.loc[after["week"] == t, cols].to_numpy(float)
    np.testing.assert_allclose(a, b, equal_nan=True)


def test_cutoffs_cover_end_of_series(raw_sales):
    df = clean_sales(raw_sales)
    cfg = BacktestConfig(horizon=4, n_folds=3)
    cuts = cutoffs(df["week"], cfg)
    assert cuts[-1] + pd.Timedelta(weeks=4) == df["week"].max()
    assert all(b - a == pd.Timedelta(weeks=4) for a, b in zip(cuts, cuts[1:], strict=False))


def test_backtest_runs_and_beats_naive(raw_sales):
    df = clean_sales(raw_sales)
    pred, imp = run_backtest(df, BacktestConfig(horizon=4, n_folds=3))
    assert len(pred) == 3 * 4 * 3
    assert (pred["week"] > pred["cutoff"]).all()
    assert pred["h"].between(1, 4).all()
    s = summarize(pred)
    assert s["overall"]["lgbm"]["wape"] < s["overall"]["naive_last"]["wape"]
    assert (pred["lgbm_p10"] <= pred["lgbm"]).all() and (pred["lgbm"] <= pred["lgbm_p90"]).all()
    assert imp.index.isin(feature_columns(4)).all()


def test_metrics():
    y, f = np.array([100.0, 200.0]), np.array([110.0, 180.0])
    assert metrics.wape(y, f) == pytest.approx(30 / 300)
    assert metrics.bias(y, f) == pytest.approx(-10 / 300)
    assert metrics.coverage(y, f - 15, f + 15) == 0.5


def test_kpi_sql_runs(raw_sales):
    out = run_kpis(clean_sales(raw_sales))
    assert out["headline"]["stores"].iloc[0] == 3
    lb = out["store_leaderboard"]
    assert lb["rank"].tolist() == [1, 2, 3] and lb["store"].iloc[0] == 1
    assert lb["cumulative_share_pct"].iloc[-1] == pytest.approx(100.0)
