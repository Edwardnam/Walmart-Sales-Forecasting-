.PHONY: install data test lint kpis backtest report all

install:
	pip install -e ".[dev]"

data:
	bash scripts/download_data.sh

test:
	pytest -q

lint:
	ruff check src tests

kpis:
	walmart-forecast kpis --data data/Walmart.csv

backtest:
	walmart-forecast backtest --data data/Walmart.csv --out reports

all: kpis backtest
