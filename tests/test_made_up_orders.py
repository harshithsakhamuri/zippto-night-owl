"""Runs the cleaning and margin SQL on a few made-up rows, one for each problem in the raw data. Needs no raw file."""
import duckdb
import pandas as pd
import pytest

from build import ROOT

COLUMNS = ["order_id", "customer_id", "store_id", "city", "created_at", "source_system", "status", "gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes", "is_test"]
ROWS = [
    ("O1", "C1", "S1", "blr", "2026-10-05T18:32:00Z", "pos", "DELIVERED", 500, 0, 25, 15, 12, False),  # 00:02 IST on 6 October
    ("O1", "C1", "S1", "Bengaluru", "2026-10-06 00:02:00", "app", "DELIVERED", 500, 0, 25, 15, 12, False),  # its copy, already fixed
    ("O2", "C2", "S1", "BANGALORE ", "2026-10-06 03:59:00", "app", "DELIVERED", 300, 100, 0, 15, 16, False),  # shares the store cost with O1
    ("O3", "C1", "S1", "Bengaluru", "2026-10-06 04:00:00", "app", "DELIVERED", 1000, 0, 15, 10, 9, False),  # first minute of the day
    ("O3-R", "C1", "S1", "Bengaluru", "2026-10-07 01:00:00", "app", "REFUNDED", -1000, 0, 0, 10, None, False),  # refunded at night
    ("O4", "C2", "S1", "Bengaluru", "2026-10-06 01:00:00", "app", "CANCELLED", 400, 0, 25, 15, None, False),
    ("O5", "C2", "S1", "Bengaluru", "2026-10-06 01:00:00", "app", "DELIVERED", 400, 0, 25, 15, 9, True),
    ("O6", "C2", "S2", "Bombay", "2026-09-27T18:30:00Z", "pos", "DELIVERED", 200, 0, 25, 15, 9, False),  # midnight of the launch
    ("O7", "C2", "S2", "Mumbai", "2026-09-27 23:59:00", "app", "DELIVERED", 200, 0, 15, 10, 9, False),  # one minute before it
]
# One order in the last minute before each hour band edge, and one on the edge.
EDGES = {
    "01:59": "00:00-02:00", "02:00": "02:00-04:00", "11:59": "04:00-12:00", "12:00": "12:00-17:00",
    "16:59": "12:00-17:00", "17:00": "17:00-22:00", "21:59": "17:00-22:00", "22:00": "22:00-24:00",
}
ROWS += [(f"E{time}", "C3", "S3", "Hyd", f"2026-10-10 {time}:00", "app", "DELIVERED", 100, 0, 15, 10, 9, False) for time in EDGES]


@pytest.fixture(scope="module")
def con():
    con = duckdb.connect()
    con.register("raw_orders", pd.DataFrame(ROWS, columns=COLUMNS))
    con.register("raw_cost_rider_by_hour", pd.DataFrame({"hour": range(24), "rider_cost_per_order": [58] * 4 + [34] * 20}))
    con.register("raw_cost_sheet", pd.DataFrame([{"gross_margin_on_goods": 0.22, "packaging_cost_per_order": 7, "night_store_cost_per_store_per_night_inr": 2300}]))
    for name in ["01_clean", "02_margins"]:
        con.execute((ROOT / f"sql/{name}.sql").read_text())
    return con


def test_cleaning_keeps_one_row_per_delivered_order(con):
    found = con.execute("select order_id, city, strftime(created_ist, '%d %H:%M'), is_night, refund_amount from orders where order_id like 'O%' order by order_id").fetchall()
    assert found == [
        ("O1", "Bengaluru", "06 00:02", True, 0),
        ("O2", "Bengaluru", "06 03:59", True, 0),
        ("O3", "Bengaluru", "06 04:00", False, 1000),
        ("O6", "Mumbai", "28 00:00", True, 0),
        ("O7", "Mumbai", "27 23:59", False, 0),
    ]


def test_every_problem_is_counted(con):
    assert [rows for (rows,) in con.execute("select rows_affected from data_quality order by step").fetchall()] == [2, 3 + len(EDGES), 1, 1, 1, 1, 1]


def test_margins_by_hand(con):
    found = con.execute("select order_id, hour_band, week, round(margin, 2), round(margin_after_refunds, 2) from since_launch where order_id like 'O%' order by order_id").fetchall()
    assert found == [
        ("O1", "00:00-02:00", 2, -1080, -1080),  # 22% of 500 + 25 - 58 - 7 - half of 2,300
        ("O2", "02:00-04:00", 2, -1171, -1171),  # 22% of (300 - 100) + 0 - 58 - 7 - half of 2,300
        ("O3", "04:00-12:00", 2, 194, -26),  # 22% of 1,000 + 15 - 34 - 7, then minus 22% of the refund
        ("O6", "00:00-02:00", 1, -2296, -2296),  # alone in its store that night
    ]


def test_hour_bands_start_on_the_hour(con):
    found = con.execute("select order_id[2:], hour_band from since_launch where order_id like 'E%'").fetchall()
    assert dict(found) == EDGES
