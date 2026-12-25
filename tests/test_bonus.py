"""Checks on the two bonus questions. Expected figures come from a separate pandas pass over the raw file, not from the SQL."""
import pandas as pd
import pytest


def test_day_orders_of_night_customers_and_others(out):
    # customers, users, day orders per user before and since launch, margin of error
    assert pd.read_csv(out / "day_orders.csv").values.tolist() == [
        ["night customers", 8968, 3.4539, 3.4391, 0.0631],
        ["other customers", 33032, 3.3991, 3.4373, 0.0331],
    ]


def test_day_orders_of_stores_open_and_closed_at_night(out):
    # stores, day orders per store and day before and since launch, the change; then the gap between the two changes and its margin of error
    assert pd.read_csv(out / "store_day_orders.csv").values.tolist() == [
        ["closed at night", 12, 91.24, 91.68, 0.44, 0.48, 1.3],
        ["open at night", 16, 91.46, 92.38, 0.93, 0.48, 1.3],
    ]


@pytest.mark.parametrize("city,actual,expected", [
    # night orders in weeks 1 to 8, then the forecast for each of the next 4 weeks with its low and high
    ("all", [3946, 3766, 3791, 3560, 3538, 3637, 3567, 3538], [3570, 3354, 3786]),
    ("Bengaluru", [1387, 1302, 1316, 1221, 1230, 1217, 1174, 1223], [1211, 1088, 1334]),
    ("Mumbai", [1220, 1128, 1133, 1074, 1062, 1137, 1108, 1111], [1105, 1030, 1179]),
    ("Gurugram", [642, 687, 686, 657, 632, 654, 662, 619], [642, 595, 689]),
    ("Hyderabad", [697, 649, 656, 608, 614, 629, 623, 585], [613, 549, 676]),
])
def test_forecast(out, city, actual, expected):
    weeks = pd.read_csv(out / "forecast.csv", index_col="week_starting").query("city == @city")
    assert weeks[weeks.kind == "actual"].orders.tolist() == actual
    forecast = weeks.loc["2026-11-23":, ["orders", "low", "high"]]
    assert forecast.index.tolist() == ["2026-11-23", "2026-11-30", "2026-12-07", "2026-12-14"]
    assert forecast.values.tolist() == [expected] * 4


@pytest.mark.parametrize("group,expected", [
    # night customers, night orders each, how many ordered 2 or more times, and how many would by chance
    ("all", [8_968, 3.272, 85.72, 85.68]),
    ("control", [4_426, 3.0703, 83.26, 83.13]),
    ("free_delivery", [4_542, 3.4685, 88.11, 87.79]),
])
def test_repeat_rate_against_chance(out, group, expected):
    rates = pd.read_csv(out / "repeat_rate.csv", index_col="experiment_group")
    assert len(rates) == 3
    assert rates.loc[group].tolist() == expected
