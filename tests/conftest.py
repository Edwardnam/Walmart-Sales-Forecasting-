import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def raw_sales() -> pd.DataFrame:
    """Small synthetic panel in the raw Kaggle format: 3 stores x 120 weeks."""
    rng = np.random.default_rng(0)
    weeks = pd.date_range("2010-02-05", periods=120, freq="7D")
    rows = []
    for store, level in [(1, 1.5e6), (2, 9e5), (3, 4e5)]:
        for i, w in enumerate(weeks):
            season = 1 + 0.15 * np.sin(2 * np.pi * i / 52)
            holiday = int(w.month == 11 and 22 <= w.day <= 28)
            sales = level * season * (1.3 if holiday else 1) * rng.lognormal(0, 0.03)
            rows.append({
                "Store": store, "Date": w.strftime("%d-%m-%Y"), "Weekly_Sales": sales,
                "Holiday_Flag": holiday, "Temperature": 60 + 20 * np.sin(i / 8),
                "Fuel_Price": 3 + 0.01 * i, "CPI": 210 + 0.05 * i, "Unemployment": 8.0,
            })
    return pd.DataFrame(rows)
