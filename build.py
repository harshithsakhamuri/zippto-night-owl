"""Rebuild every output from the raw zip: python build.py"""
import json
import zipfile
from pathlib import Path
from statistics import NormalDist

import duckdb
import pandas as pd

ROOT = Path(__file__).parent
RAW_ZIP = ROOT / "data/raw/1797833337810-zippto_night_owl_v1.1.zip"


def build(out_dir):
    con = duckdb.connect()
    # DuckDB has no normal distribution, and the p-values need one.
    con.create_function("normal_cdf", NormalDist().cdf, ["DOUBLE"], "DOUBLE")
    with zipfile.ZipFile(RAW_ZIP) as raw:
        for name in ["orders", "customers", "stores", "cost_rider_by_hour", "experiment_assignment"]:
            con.register(f"raw_{name}", pd.read_csv(raw.open(f"{name}.csv")))
        con.register("raw_cost_sheet", pd.DataFrame([json.load(raw.open("cost_sheet.json"))]))
    for name in ["01_clean", "02_margins", "04_experiment", "05_bonus", "06_dashboard", "07_store_plans", "08_cleaning_checks"]:
        con.execute((ROOT / f"sql/{name}.sql").read_text())
    answers = []
    for block in (ROOT / "sql/03_answers.sql").read_text().split("-- Q")[1:]:
        question, query = block.strip().split("\n", 1)
        rows = con.execute(query).fetchall()
        answers.append([question, "; ".join(" ".join(map(str, row)) for row in rows), query])
    out_dir.mkdir(exist_ok=True)
    for table in ["orders", "dashboard"]:
        con.sql(f"select * from {table} order by order_id").write_parquet(out_dir / f"{table}.parquet")
    for table, order in [
        ("data_quality", "step"),
        ("cleaning_checks", "line"),
        ("cleaning_mistakes", "line"),
        ("margins", "period desc, hour_band, city"),
        ("break_even", "city"),
        ("experiment", "line"),
        ("waiver_cost", "line"),
        ("night_order_types", "type, delivery"),
        ("day_orders", "customers"),
        ("repeat_rate", "experiment_group"),
        ("store_day_orders", "stores"),
        ("forecast", "week_starting, city"),
        ("store_plans", "fee desc, city, stores_open"),
        ("closing_risk", "moved_pct"),
        ("who_pays", "line"),
        ("night_customers", "city"),
        ("store_choice", "repeat_orders"),
    ]:
        con.sql(f"select * from {table} order by {order}").write_csv(out_dir / f"{table}.csv")
    con.from_df(pd.DataFrame(answers, columns=["question", "answer", "query"])).write_csv(out_dir / "answers.csv")


if __name__ == "__main__":
    build(ROOT / "data/clean")
