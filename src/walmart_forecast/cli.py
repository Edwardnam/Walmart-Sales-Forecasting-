"""Command line entry point: `walmart-forecast {kpis,holiday,backtest}`."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from . import plots
from .backtest import BacktestConfig, run_backtest, summarize
from .data import load_sales
from .holiday import holiday_lift, raw_lift
from .kpis import run_kpis


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="walmart-forecast")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ["kpis", "holiday", "backtest"]:
        s = sub.add_parser(name)
        s.add_argument("--data", default="data/Walmart.csv")
        s.add_argument("--out", default="reports")
    sub.choices["backtest"].add_argument("--horizon", type=int, default=4)
    sub.choices["backtest"].add_argument("--folds", type=int, default=13)
    args = p.parse_args(argv)

    df = load_sales(args.data)
    out = Path(args.out)
    (out / "figures").mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 160)

    if args.cmd == "kpis":
        for name, tbl in run_kpis(df).items():
            print(f"\n== {name}\n{tbl.head(15).to_string(index=False)}")
            tbl.to_csv(out / f"kpi_{name}.csv", index=False)

    elif args.cmd == "holiday":
        tbl = holiday_lift(df)
        print(f"Raw holiday-week lift: {raw_lift(df):+.1%}")
        print(tbl.round(4).to_string(index=False))
        tbl.to_csv(out / "holiday_lift.csv", index=False)
        raw = run_kpis(df)["holiday_raw_lift"]
        plots.holiday_effects(tbl, raw, out / "figures" / "holiday_effects.png")

    elif args.cmd == "backtest":
        cfg = BacktestConfig(horizon=args.horizon, n_folds=args.folds)
        pred, imp = run_backtest(df, cfg)
        summary = summarize(pred)
        summary["config"] = vars(cfg)
        (out / "metrics.json").write_text(json.dumps(summary, indent=2, default=str))
        pred.to_csv(out / "backtest_predictions.csv", index=False)
        imp.to_csv(out / "feature_importance.csv", header=["gain"])
        first_test = pred["week"].min()
        plots.chain_forecast(pred, df[df["week"] < first_test], out / "figures" / "backtest.png")
        plots.model_comparison(summary, out / "figures" / "model_comparison.png")
        plots.importance(imp, out / "figures" / "feature_importance.png")
        print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
