"""Rebuild every output from the raw zip: python build.py"""
import zipfile
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).parent
RAW_ZIP = ROOT / "data/raw/1797833337810-zippto_night_owl_v1.1.zip"


def build(out_dir):
    con = duckdb.connect()
    with zipfile.ZipFile(RAW_ZIP) as raw:
        con.register("raw_orders", pd.read_csv(raw.open("orders.csv")))
    con.execute((ROOT / "sql/01_clean.sql").read_text())
    out_dir.mkdir(exist_ok=True)
    con.sql("select * from orders order by order_id").write_parquet(out_dir / "orders.parquet")
    con.sql("select * from data_quality order by step").write_csv(out_dir / "data_quality.csv")


if __name__ == "__main__":
    build(ROOT / "data/clean")
