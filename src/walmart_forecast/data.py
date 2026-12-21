"""Loading, cleaning and validating the raw Walmart weekly sales file."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

RAW_COLUMNS = {
    "Store": "store",
    "Date": "week",
    "Weekly_Sales": "sales",
    "Holiday_Flag": "holiday",
    "Temperature": "temperature",
    "Fuel_Price": "fuel_price",
    "CPI": "cpi",
    "Unemployment": "unemployment",
}

# The four holiday weeks flagged in the dataset, identified by calendar month.
HOLIDAY_BY_MONTH = {2: "super_bowl", 9: "labor_day", 11: "thanksgiving", 12: "christmas"}


def load_sales(path: str | Path) -> pd.DataFrame:
    """Read Walmart.csv and return a tidy, sorted, validated frame."""
    raw = pd.read_csv(path)
    return clean_sales(raw)


def clean_sales(raw: pd.DataFrame) -> pd.DataFrame:
    missing = set(RAW_COLUMNS) - set(raw.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    df = raw.rename(columns=RAW_COLUMNS)[list(RAW_COLUMNS.values())].copy()
    df["week"] = pd.to_datetime(df["week"], format="%d-%m-%Y")
    df["store"] = df["store"].astype(int)
    df["holiday"] = df["holiday"].astype(int)
    df["holiday_name"] = "none"
    is_hol = df["holiday"] == 1
    df.loc[is_hol, "holiday_name"] = df.loc[is_hol, "week"].dt.month.map(HOLIDAY_BY_MONTH)
    df = df.sort_values(["store", "week"]).reset_index(drop=True)
    validate(df)
    return df


def validate(df: pd.DataFrame) -> None:
    """Fail loudly on the data problems that would silently break lag features."""
    if df.duplicated(["store", "week"]).any():
        raise ValueError("duplicate store-week rows")
    if (df["sales"] <= 0).any():
        raise ValueError("non-positive weekly sales")
    if df["holiday_name"].isna().any():
        raise ValueError("holiday flag set in an unexpected month")
    weeks = df["week"].drop_duplicates().sort_values()
    gaps = weeks.diff().dropna().dt.days.unique()
    if len(gaps) and set(gaps) != {7}:
        raise ValueError(f"weeks are not evenly spaced: gaps {sorted(gaps)}")
    per_store = df.groupby("store")["week"].nunique()
    if per_store.nunique() != 1:
        raise ValueError("unbalanced panel: stores have different numbers of weeks")
