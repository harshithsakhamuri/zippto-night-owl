"""Works out every order a second time, in pandas from the raw file, and compares it with the SQL and with every filter of the dashboard."""
import json
import zipfile
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations_with_replacement, product

import duckdb
import pandas as pd
import pytest

import build
import metrics

CITIES = {"bangalore": "Bengaluru", "blr": "Bengaluru", "bombay": "Mumbai", "gurgaon": "Gurugram", "hyd": "Hyderabad"}
BANDS = {"00:00-02:00": (0, 2), "02:00-04:00": (2, 4), "04:00-12:00": (4, 12), "12:00-17:00": (12, 17), "17:00-22:00": (17, 22), "22:00-24:00": (22, 24)}
pytestmark = pytest.mark.skipif(not build.RAW_ZIP.exists(), reason="needs the raw data")


@pytest.fixture(scope="module")
def orders():
    with zipfile.ZipFile(build.RAW_ZIP) as raw:
        orders, riders = pd.read_csv(raw.open("orders.csv")), pd.read_csv(raw.open("cost_rider_by_hour.csv"))
        groups = pd.read_csv(raw.open("experiment_assignment.csv"))
        costs = json.load(raw.open("cost_sheet.json"))
    in_utc = orders.created_at.str.endswith("Z")
    orders["created_ist"] = pd.to_datetime(orders.created_at.str[:19].str.replace("T", " ")) + pd.to_timedelta(in_utc * 330, unit="min")
    city = orders.city.str.strip().str.lower()
    orders["city"] = city.map(CITIES).fillna(city.str.capitalize())
    orders = orders.drop_duplicates(["order_id", "status"])
    orders = orders[(orders.status == "DELIVERED") & ~orders.is_test & (orders.created_ist >= "2026-09-28")]

    orders["hour"] = orders.created_ist.dt.hour
    orders["week"] = (orders.created_ist - pd.Timestamp("2026-09-28")).dt.days // 7 + 1
    orders["period"] = (orders.hour < 4).map({True: "night", False: "day"})
    orders["on_time"] = orders.delivered_minutes <= orders.promised_minutes
    orders["experiment_group"] = orders.customer_id.map(groups.set_index("customer_id").experiment_group)
    net_revenue = costs["gross_margin_on_goods"] * (orders.gmv - orders.discount) + orders.delivery_fee
    orders["margin_before_store"] = net_revenue - orders.hour.map(riders.set_index("hour").rider_cost_per_order) - costs["packaging_cost_per_order"]
    orders_that_night = orders.groupby(["store_id", orders.created_ist.dt.date, "period"]).order_id.transform("count")
    store_cost = costs["night_store_cost_per_store_per_night_inr"] / orders_that_night * (orders.period == "night")
    orders["margin"] = orders.margin_before_store - store_cost
    return orders


def test_every_order_has_the_same_margin(out, orders):
    columns = ["order_id", "city", "period", "created_ist", "margin"]
    ours = duckdb.read_parquet(out / "dashboard.parquet").df()[columns]
    theirs = orders.sort_values("order_id")[columns].reset_index(drop=True)
    pd.testing.assert_frame_equal(ours, theirs, check_dtype=False)


@pytest.mark.parametrize("band", ["All", *BANDS])
def test_every_filter_choice_gives_the_same_figures(out, orders, band):
    """One city or all, one group or both, and all 36 week ranges: 540 choices for each hour band."""
    con = duckdb.connect()
    con.execute("set threads = 1")  # the week ranges run side by side instead
    columns = "customer_id, city, hour_band, experiment_group, week, period, gmv, margin_before_store, margin, on_time"
    con.execute(f"create table orders as select {columns} from '{out / 'dashboard.parquet'}'")
    first_hour, last_hour = BANDS.get(band, (0, 24))
    orders = orders[orders.hour.between(first_hour, last_hour - 1)]

    def check(weeks):
        first_week, last_week = weeks
        page = con.cursor()
        customers = orders[orders.week.between(first_week, last_week)].groupby(["period", "city", "experiment_group", "customer_id"], as_index=False).agg(
            orders=("gmv", "size"), gmv=("gmv", "sum"), before_store=("margin_before_store", "sum"), margin=("margin", "sum"), on_time=("on_time", "sum")
        )
        for city, group in product(["All", *sorted(set(CITIES.values()))], ["All", "control", "free_delivery"]):
            chosen = customers[customers.city.eq(city) | (city == "All")]
            chosen = chosen[chosen.experiment_group.eq(group) | (group == "All")]
            total = chosen.groupby("period")[["orders", "gmv", "before_store", "margin", "on_time"]].sum()
            expected = pd.DataFrame({
                "orders": total.orders,
                "gmv": total.gmv,
                "order_value": total.gmv / total.orders,
                "margin_before_store": total.before_store / total.orders,
                "margin": total.margin / total.orders,
                "total_margin": total.margin,
                "repeat_rate": 100 * chosen.orders.ge(2).groupby(chosen.period).mean(),
                "on_time": 100 * total.on_time / total.orders,
            })
            page.execute(metrics.PICKED, {
                "cities": list(set(CITIES.values())) if city == "All" else [city],
                "hour_bands": list(BANDS) if band == "All" else [band],
                "groups": ["control", "free_delivery"] if group == "All" else [group],
                "first_week": first_week,
                "last_week": last_week,
            })
            shown = page.execute(metrics.measures_sql("period", "picked")).df().set_index("period")
            assert list(shown.columns) == list(expected.columns) and list(shown.index) == list(expected.index)
            # Half of the last digit shown: Rs 1 for the total margin, 0.01 for the rest.
            assert ((shown - expected).abs() <= [0.5001 if column == "total_margin" else 0.0051 for column in expected]).all(axis=None), (city, group, weeks)
        return 15

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(check, combinations_with_replacement(range(1, 9), 2))) == 540
