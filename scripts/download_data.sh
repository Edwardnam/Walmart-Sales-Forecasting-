#!/usr/bin/env bash
# Downloads the Walmart weekly sales dataset (45 stores, Feb 2010 - Oct 2012) from Kaggle.
# Requires the Kaggle CLI (`pip install kaggle`) and an API token in ~/.kaggle/kaggle.json.
# Manual alternative: download Walmart.csv from
#   https://www.kaggle.com/datasets/yasserh/walmart-dataset
# and save it as data/Walmart.csv.
set -euo pipefail
mkdir -p data
kaggle datasets download -d yasserh/walmart-dataset -p data --unzip
ls -l data/Walmart.csv
