# Walmart Weekly Sales: KPI Analysis and Store-Level Forecasting

[![CI](https://github.com/Edwardnam/Walmart-Sales-Forecasting-/actions/workflows/ci.yml/badge.svg)](https://github.com/Edwardnam/Walmart-Sales-Forecasting-/actions/workflows/ci.yml)

**Stack:** Python (pandas, LightGBM, statsmodels) · SQL (DuckDB, BigQuery-compatible) · pytest + GitHub Actions · Tableau · Excel

**What this project does:** turns 6,435 store-weeks of Walmart sales into (1) a SQL KPI layer, (2) a controlled estimate of what each holiday is actually worth, and (3) a backtested 1–4 week store-level forecast with calibrated prediction intervals, all reproducible from one command.

![Backtest](reports/figures/backtest.png)

---

## Results at a glance

| Question | Answer |
|---|---|
| How accurate is the forecast? | **4.5% WAPE** at store-week level, 1–4 weeks ahead, over 52 weeks of rolling-origin backtest (2,340 forecasts). **3.0% WAPE** on the chain total. |
| Is it better than a simple rule? | **18% lower error** than "same week last year" (5.6%) and **67% lower** than "same as last week" (13.8%). |
| Can planners trust the ranges? | The 80% prediction interval covers **81.8%** of actual outcomes (conformal calibration). |
| Do holidays matter? | Only Thanksgiving week, strongly: **+37.5%** vs. other November weeks at the same store. The flagged "Christmas" week (Dec 30/31) is **−26%**, because it is the week *after* Christmas. |
| Did sales fall in 2012? | **No.** On a like-for-like basis (same weeks of the year), 2012 was **+2.5%** vs. 2011. Calendar-year totals look lower only because the data stops in October. |

---

## 1. Business problem

Store managers order inventory and schedule labor 1–4 weeks ahead. Under-forecasting means empty shelves on peak weeks; over-forecasting means excess stock and idle labor. The goals:

1. Give leadership a correct, reproducible KPI view (growth, store tiers, holiday effects).
2. Produce store-level forecasts for the next 4 weeks that beat the rules of thumb planners use today, with ranges they can plan safety stock against.

**Data:** [Walmart Dataset (Kaggle)](https://www.kaggle.com/datasets/yasserh/walmart-dataset), 45 stores x 143 weeks (2010-02-05 to 2012-10-26), with holiday flags, temperature, fuel price, CPI and unemployment. See [data/README.md](data/README.md).

---

## 2. KPI layer (SQL)

All KPIs live in [`sql/kpis.sql`](sql/kpis.sql) and run on DuckDB (`make kpis`); the SQL is portable to BigQuery or Snowflake.

| KPI | Value |
|---|---|
| Total sales | **$6.74B** across 45 stores |
| Average sales per store-week | **$1.05M** |
| Like-for-like growth (39 matched weeks) | 2011: −0.6% · 2012: **+2.5%** |
| Top 10 stores' share of sales | **39%** |
| #1 store | Store 20, **$301M** (Store 4: $300M, Store 14: $289M) |

**Store tiers** (equal thirds by total sales):

| Tier | Stores | Total sales range | Avg weekly sales | Share of chain |
|---|---|---|---|---|
| Tier 1 | 15 | $194M – $301M | $1.69M | 53.8% |
| Tier 2 | 15 | $101M – $189M | $0.99M | 31.4% |
| Tier 3 | 15 | $37M – $91M | $0.47M | 14.8% |

Growth is uneven: like-for-like 2012 vs. 2011 ranges from **+14.4% (Store 38)** to **−17.5% (Store 36)**, so store-level targets beat a single chain-wide plan.

![Tableau Dashboard](assets/dashboard_tableau.png)

---

## 3. What is a holiday actually worth?

The common "holiday weeks sell +7.8% more" number compares holiday weeks to *all* other weeks, so it mixes the holiday with the season it falls in. [`holiday.py`](src/walmart_forecast/holiday.py) fits

`log(sales) ~ holiday dummies + store fixed effects + year-month fixed effects`

with standard errors clustered by store, so each holiday is compared with other weeks of the **same month at the same store**.

![Holiday effects](reports/figures/holiday_effects.png)

| Holiday week | Lift vs. same month (95% CI) |
|---|---|
| Thanksgiving | **+37.5%** (+30.5% to +44.9%) |
| Labor Day | +6.7% (+4.7% to +8.7%) |
| Super Bowl | +3.4% (+2.3% to +4.6%) |
| "Christmas" (week of Dec 30/31) | **−26.2%** (−28.9% to −23.5%) |

**So what:** the +7.8% average hides one large effect and one negative one. Holiday staffing and inventory plans should be built around Thanksgiving week and the weeks *before* Christmas; the flagged Christmas week is a post-holiday trough and should be planned lean.

---

## 4. Forecasting

### Approach
- **Target:** weekly sales per store, 1–4 weeks ahead (direct multi-horizon).
- **Model:** one global LightGBM model across all 45 stores, trained on log sales.
- **Features** ([`features.py`](src/walmart_forecast/features.py)): sales lags and rolling stats that end at the forecast origin, same-week-last-year, a re-levelled seasonal-naive signal, week-of-year, holiday type, weeks until the next peak, and macro variables.
- **No leakage by construction:** every feature for week *t* uses data from *t − horizon* or earlier. Macro variables (CPI, fuel, unemployment, temperature) are lagged too, since their future values are unknown when you forecast. A unit test changes all data after the origin and checks that no feature moves.
- **Prediction intervals:** conformalized quantile regression. Quantile models for the 10th and 90th percentiles are widened by their miss rate on a held-out calibration window, so the 80% band covers about 80% in practice instead of the 67% the raw quantile models gave.

### Evaluation
Rolling-origin backtest: re-train at 13 cutoffs, each forecasting the next 4 weeks, covering the final 52 weeks (Nov 2011 to Oct 2012) so a full holiday season is in the test set.

![Model comparison](reports/figures/model_comparison.png)

| Model | WAPE (all) | WAPE (Nov–Dec) | Bias |
|---|---|---|---|
| Naive (last week) | 13.8% | 21.3% | +5.9% |
| Seasonal naive (same week last year) | 5.6% | 5.9% | −2.3% |
| LightGBM (global) | 4.6% | 6.8% | +0.2% |
| **LightGBM + seasonal naive (average)** | **4.5%** | **5.4%** | −1.0% |

WAPE = Σ|actual − forecast| / Σ actual. Full output: [`reports/metrics.json`](reports/metrics.json).

**What I learned from the errors:**
- LightGBM is best in normal weeks but **worse than seasonal naive in Nov–Dec**: with only one prior holiday season in the training data, it can't learn holiday peaks well. Averaging it with seasonal naive fixes this (5.4% in Nov–Dec) and is the version I'd ship.
- Store identity and the 13-week run-rate drive most of the model ([feature importance](reports/figures/feature_importance.png)); macro variables add almost nothing, which matches their weak correlation with sales (|r| ≤ 0.11).
- Median store WAPE is 4.3%; the hardest store (35) is 7.3%, a candidate for a store-specific review.

---

## 5. Recommendations

1. **Plan around Thanksgiving week, not "holidays".** It is the only large positive holiday effect (+37.5%). Pull inventory and labor forward for it, and plan the post-Christmas week lean.
2. **Replace "same week last year" with the ensemble forecast.** It cuts store-week error by ~18% overall and ~8% in Nov–Dec. Use the 80% interval's upper bound for safety stock on A-items.
3. **Manage stores by tier and by trend.** Tier 1 is 54% of sales; within each tier, growth varies by over 30 points. Review the fastest-declining stores (36, 14, 21) first.
4. **Don't steer weekly operations by macro data.** Fuel, CPI and unemployment barely move weekly sales; keep them for scenario planning.
5. **Get better holiday data.** Only two holiday seasons exist here. Adding store metadata (size, format, region) and promotion calendars is the highest-value next step for accuracy.

---

## 6. Reproduce it

```bash
pip install -e ".[dev]"
make data        # downloads Walmart.csv with the Kaggle CLI (or place it in data/ manually)
make kpis        # SQL KPIs -> reports/kpi_*.csv
walmart-forecast holiday   # holiday lift regression -> reports/holiday_lift.csv
make backtest    # 13-fold backtest -> reports/metrics.json, figures   (~20s on a laptop)
make test        # unit tests, including the leakage test
```

```
├── src/walmart_forecast/
│   ├── data.py        # load + validate (duplicates, gaps, unbalanced panel)
│   ├── features.py    # leakage-safe lag/rolling/calendar features
│   ├── models.py      # baselines + LightGBM with conformal intervals
│   ├── backtest.py    # rolling-origin evaluation + metrics summary
│   ├── holiday.py     # fixed-effects holiday lift
│   ├── kpis.py        # runs sql/kpis.sql on DuckDB
│   └── cli.py
├── sql/kpis.sql
├── tests/             # pytest suite, runs in CI on every push
├── reports/           # generated metrics, predictions and figures
└── assets/            # original EDA charts and Tableau dashboard
```

---

## Corrections to the earlier version of this report

Rebuilding the analysis as code surfaced errors in the first write-up, corrected above:

| Earlier claim | Corrected |
|---|---|
| $584M total sales, 6,445 rows | **$6.74B**, 6,435 rows |
| Avg weekly sales ~$999K | **$1.05M** |
| Store 10 is #1 at $271M | **Store 20 is #1 at $301M**; Store 10 is #6 |
| 2012 down 8–10% vs 2011 | Artifact of a partial year. Like-for-like **+2.5%** |
| Holiday lift +7.8% across holidays | +7.8% is the raw average, driven mostly by Thanksgiving (+37.5%); the Christmas-flagged week is down 26% |

## Caveats
- Only ~2.7 years of history, so only one holiday season (2011) is out of sample.
- No store attributes (size, format, region) or promotion data are available.
- The Kaggle dataset's Christmas flag marks the week ending Dec 30/31, not the peak week.

## Earlier EDA charts
The original Python and Tableau EDA charts are kept in [`assets/`](assets/) (seasonality heatmap, rolling averages, correlation matrix, macro scatter plots).

---

For more of my projects, see my **[LinkedIn](https://www.linkedin.com/in/nam-ngo-b48780206/)**.
