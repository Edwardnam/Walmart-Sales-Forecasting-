"""Runs the KPI SQL in `sql/kpis.sql` with DuckDB against the cleaned data."""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pandas as pd

SQL_FILE = Path(__file__).resolve().parents[2] / "sql" / "kpis.sql"


def load_queries(path: Path = SQL_FILE) -> dict[str, str]:
    """Split the SQL file on `-- name: <query_name>` markers."""
    text = path.read_text()
    parts = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip().rstrip(";") for i in range(1, len(parts), 2)}


def run_kpis(df: pd.DataFrame, path: Path = SQL_FILE) -> dict[str, pd.DataFrame]:
    con = duckdb.connect()
    con.register("sales", df)
    return {name: con.execute(q).df() for name, q in load_queries(path).items()}
