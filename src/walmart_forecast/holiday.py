"""Holiday lift with store and calendar controls.

The raw "holiday weeks sell 7.8% more" number mixes up holidays with the months they fall
in. Here each holiday week is compared with other weeks of the *same month and year at the
same store* (store, year-month fixed effects), with standard errors clustered by store.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf


def raw_lift(df: pd.DataFrame) -> float:
    m = df.groupby("holiday")["sales"].mean()
    return float(m[1] / m[0] - 1)


def holiday_lift(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["log_sales"] = np.log(d["sales"])
    d["ym"] = d["week"].dt.strftime("%Y-%m")
    for name in ["super_bowl", "labor_day", "thanksgiving", "christmas"]:
        d[name] = (d["holiday_name"] == name).astype(int)
    fit = smf.ols(
        "log_sales ~ super_bowl + labor_day + thanksgiving + christmas + C(store) + C(ym)",
        data=d,
    ).fit(cov_type="cluster", cov_kwds={"groups": d["store"]})
    rows = []
    for name in ["super_bowl", "labor_day", "thanksgiving", "christmas"]:
        b, se = fit.params[name], fit.bse[name]
        rows.append(
            {
                "holiday": name,
                "lift_vs_same_month": np.expm1(b),
                "ci_low": np.expm1(b - 1.96 * se),
                "ci_high": np.expm1(b + 1.96 * se),
                "p_value": fit.pvalues[name],
                "n_store_weeks": int(d[name].sum()),
            }
        )
    return pd.DataFrame(rows)
