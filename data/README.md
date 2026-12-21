# Data

`Walmart.csv` is not committed. Run `make data` (Kaggle CLI) or download it manually from
[Kaggle: Walmart Dataset](https://www.kaggle.com/datasets/yasserh/walmart-dataset) into this folder.

Expected shape: **6,435 rows x 8 columns**, 45 stores x 143 weeks (2010-02-05 to 2012-10-26).

| Column | Meaning |
|---|---|
| Store | Store id (1-45) |
| Date | Week date, `DD-MM-YYYY` (all Fridays) |
| Weekly_Sales | Store sales for the week (USD) |
| Holiday_Flag | 1 if the week contains Super Bowl, Labor Day, Thanksgiving or Christmas |
| Temperature | Average regional temperature (F) |
| Fuel_Price | Regional fuel price ($/gal) |
| CPI | Consumer price index |
| Unemployment | Regional unemployment rate (%) |
