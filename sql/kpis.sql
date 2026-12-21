-- KPI layer. Runs on DuckDB (`walmart-forecast kpis`) and ports to BigQuery/Snowflake with
-- minor changes. Input table `sales` has one row per store-week (see src/walmart_forecast/data.py).

-- name: headline
SELECT
    COUNT(*)                         AS store_weeks,
    COUNT(DISTINCT store)            AS stores,
    MIN(week)                        AS first_week,
    MAX(week)                        AS last_week,
    ROUND(SUM(sales) / 1e9, 3)       AS total_sales_bn,
    ROUND(AVG(sales) / 1e6, 3)       AS avg_store_week_m
FROM sales;

-- name: yoy_like_for_like
-- 2012 data stops in October, so calendar-year totals are not comparable. Compare only
-- the weeks of the year that exist in every year (Feb through Oct).
WITH weekly AS (
    SELECT YEAR(week) AS yr, WEEKOFYEAR(week) AS wk, SUM(sales) AS sales
    FROM sales GROUP BY 1, 2
),
common AS (
    SELECT wk FROM weekly GROUP BY wk HAVING COUNT(DISTINCT yr) = 3
),
by_year AS (
    SELECT yr, SUM(sales) AS sales, COUNT(*) AS weeks
    FROM weekly WHERE wk IN (SELECT wk FROM common) GROUP BY yr
)
SELECT
    yr,
    weeks,
    ROUND(sales / 1e9, 3) AS sales_bn,
    ROUND(100 * (sales / LAG(sales) OVER (ORDER BY yr) - 1), 2) AS yoy_pct
FROM by_year ORDER BY yr;

-- name: store_leaderboard
WITH s AS (
    SELECT store, SUM(sales) AS total_sales, AVG(sales) AS avg_week,
           STDDEV_SAMP(sales) / AVG(sales) AS cv
    FROM sales GROUP BY store
)
SELECT
    RANK() OVER (ORDER BY total_sales DESC)                        AS rank,
    store,
    ROUND(total_sales / 1e6, 1)                                    AS total_sales_m,
    ROUND(avg_week / 1e6, 3)                                       AS avg_week_m,
    ROUND(cv, 3)                                                   AS volatility_cv,
    CASE NTILE(3) OVER (ORDER BY total_sales DESC)
        WHEN 1 THEN 'Tier 1' WHEN 2 THEN 'Tier 2' ELSE 'Tier 3' END AS tier,
    ROUND(100 * SUM(total_sales) OVER (ORDER BY total_sales DESC)
          / SUM(total_sales) OVER (), 1)                           AS cumulative_share_pct
FROM s ORDER BY rank;

-- name: tier_summary
WITH s AS (
    SELECT store, SUM(sales) AS total_sales, AVG(sales) AS avg_week
    FROM sales GROUP BY store
),
t AS (
    SELECT *, NTILE(3) OVER (ORDER BY total_sales DESC) AS tier FROM s
)
SELECT
    'Tier ' || tier                                        AS tier,
    COUNT(*)                                               AS stores,
    ROUND(MIN(total_sales) / 1e6, 0)                       AS min_total_m,
    ROUND(MAX(total_sales) / 1e6, 0)                       AS max_total_m,
    ROUND(AVG(avg_week) / 1e6, 3)                          AS avg_week_m,
    ROUND(100 * SUM(total_sales) / SUM(SUM(total_sales)) OVER (), 1) AS share_pct
FROM t GROUP BY tier ORDER BY tier;

-- name: store_growth_like_for_like
-- Which stores are growing? 2012 vs 2011 over the same weeks of the year.
WITH w AS (
    SELECT store, YEAR(week) AS yr, WEEKOFYEAR(week) AS wk, sales FROM sales
),
common AS (
    SELECT DISTINCT wk FROM w WHERE yr = 2012
)
SELECT
    store,
    ROUND(100 * (SUM(sales) FILTER (WHERE yr = 2012)
               / SUM(sales) FILTER (WHERE yr = 2011) - 1), 2) AS growth_2012_vs_2011_pct
FROM w WHERE wk IN (SELECT wk FROM common) AND yr IN (2011, 2012)
GROUP BY store ORDER BY growth_2012_vs_2011_pct DESC;

-- name: holiday_raw_lift
SELECT
    holiday_name,
    COUNT(*)                                           AS store_weeks,
    ROUND(AVG(sales) / 1e6, 3)                         AS avg_sales_m,
    ROUND(100 * (AVG(sales) / (SELECT AVG(sales) FROM sales WHERE holiday = 0) - 1), 2)
                                                       AS lift_vs_non_holiday_pct
FROM sales GROUP BY holiday_name ORDER BY lift_vs_non_holiday_pct DESC;
