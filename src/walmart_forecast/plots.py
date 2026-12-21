"""Report figures written by the CLI."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

plt.rcParams.update({"figure.dpi": 120, "axes.spines.top": False, "axes.spines.right": False})
INK, MUTED, ACCENT, BASE = "#1f2937", "#9ca3af", "#2563eb", "#f59e0b"


def chain_forecast(pred: pd.DataFrame, history: pd.DataFrame, out: Path) -> None:
    total = pred.groupby("week")[["sales", "lgbm", "lgbm_p10", "lgbm_p90", "seasonal_naive"]].sum()
    hist = history.groupby("week")["sales"].sum()
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(hist.index, hist / 1e6, color=MUTED, lw=1, label="Actual (history)")
    ax.fill_between(total.index, total["lgbm_p10"] / 1e6, total["lgbm_p90"] / 1e6,
                    color=ACCENT, alpha=0.15, label="80% conformal interval (sum of store bands)")
    ax.plot(total.index, total["sales"] / 1e6, color=INK, lw=1.6, label="Actual (test)")
    ax.plot(total.index, total["lgbm"] / 1e6, color=ACCENT, lw=1.6, label="LightGBM, 1-4 wk ahead")
    ax.plot(total.index, total["seasonal_naive"] / 1e6, color=BASE, lw=1, ls="--",
            label="Seasonal naive")
    ax.set_ylabel("Chain weekly sales ($M)")
    ax.set_title("Rolling-origin backtest: 13 re-trains over the final 52 weeks", loc="left")
    ax.legend(frameon=False, fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def model_comparison(summary: dict, out: Path) -> None:
    names = {"naive_last": "Naive (last week)", "seasonal_naive": "Seasonal naive",
             "lgbm": "LightGBM (global)", "ensemble": "LightGBM + seasonal naive"}
    overall = [summary["overall"][k]["wape"] * 100 for k in names]
    q4 = [summary["segments"]["q4_weeks"][k] * 100 for k in names]
    fig, ax = plt.subplots(figsize=(7, 3.8))
    y = range(len(names))
    ax.barh([i + 0.2 for i in y], overall, height=0.38, color=ACCENT, label="All test weeks")
    ax.barh([i - 0.2 for i in y], q4, height=0.38, color=BASE, label="Nov-Dec weeks")
    for i, (a, b) in enumerate(zip(overall, q4, strict=True)):
        ax.text(a + 0.2, i + 0.2, f"{a:.1f}%", va="center", fontsize=8)
        ax.text(b + 0.2, i - 0.2, f"{b:.1f}%", va="center", fontsize=8)
    ax.set_yticks(list(y), list(names.values()))
    ax.set_xlabel("Store-week WAPE (lower is better)")
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def importance(imp: pd.Series, out: Path, top: int = 12) -> None:
    s = (imp / imp.sum()).head(top)[::-1]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.barh(s.index, s.values * 100, color=ACCENT)
    ax.set_xlabel("Share of total gain (%)")
    ax.set_title("What drives the forecast (LightGBM gain, averaged over folds)", loc="left",
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def holiday_effects(tbl: pd.DataFrame, raw: pd.DataFrame, out: Path) -> None:
    t = tbl.set_index("holiday")
    r = raw.set_index("holiday_name")["lift_vs_non_holiday_pct"]
    order = ["thanksgiving", "super_bowl", "labor_day", "christmas"]
    fig, ax = plt.subplots(figsize=(7, 3.4))
    for i, h in enumerate(order):
        lo, hi, mid = (t.loc[h, c] * 100 for c in ["ci_low", "ci_high", "lift_vs_same_month"])
        ax.plot([lo, hi], [i, i], color=ACCENT, lw=2)
        ax.plot(mid, i, "o", color=ACCENT, label="Controlled (store + month FE)" if i == 0 else "")
        raw_label = "Raw vs. all non-holiday weeks" if i == 0 else ""
        ax.plot(r[h], i, "x", color=BASE, ms=8, label=raw_label)
    ax.axvline(0, color=MUTED, lw=1)
    ax.set_yticks(range(len(order)), [o.replace("_", " ").title() for o in order])
    ax.set_xlabel("Sales lift in holiday week (%)")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
