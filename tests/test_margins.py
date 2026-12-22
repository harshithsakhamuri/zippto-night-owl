"""Checks on the margins. Expected figures come from a separate pandas pass over the raw file, not from the SQL."""
import pandas as pd
import pytest


@pytest.fixture(scope="session")
def margins(out):
    return pd.read_csv(out / "margins.csv").set_index(["period", "hour_band", "city"]).sort_index()


def test_one_row_per_hour_band_and_city_plus_totals(margins):
    assert len(margins) == 40  # (6 hour bands + the night and day totals) x (4 cities + all)


def test_night_build_up(margins):
    assert margins.loc[("night", "all", "all")].to_dict() == {
        "orders": 29_343, "gmv": 475.08, "discount": 10.84, "delivery_fee": 11.58, "net_revenue": 113.71,
        "rider_cost": 58, "packaging": 7, "margin_before_store": 48.71,
        "store_cost": 70.23,  # Rs 2,300 x 16 stores x 56 nights / 29,343 orders
        "margin": -21.52, "margin_after_refunds": -24.36,
    }


def test_day_build_up(margins):
    assert margins.loc[("day", "all", "all")].to_dict() == {
        "orders": 144_383, "gmv": 575.30, "discount": 11.73, "delivery_fee": 15, "net_revenue": 138.99,
        "rider_cost": 34.81, "packaging": 7, "margin_before_store": 97.17,
        "store_cost": 0,
        "margin": 97.17, "margin_after_refunds": 94.88,
    }


@pytest.mark.parametrize("period,hour_band,expected", [
    ("night", "00:00-02:00", [-1.94, -9.30, -50.99, -52.46, -21.49]),
    ("night", "02:00-04:00", [-1.34, -9.70, -49.84, -51.35, -21.60]),
    ("night", "all", [-1.77, -9.41, -50.65, -52.14, -21.52]),
    ("day", "04:00-12:00", [97.70, 97.62, 98.12, 96.94, 97.61]),
    ("day", "12:00-17:00", [99.50, 98.39, 99.33, 98.11, 98.88]),
    ("day", "17:00-22:00", [96.97, 97.74, 98.04, 97.99, 97.58]),
    ("day", "22:00-24:00", [88.85, 90.41, 90.26, 91.37, 90.02]),
    ("day", "all", [96.98, 97.14, 97.63, 97.14, 97.17]),
])
def test_margin_by_hour_band_and_city(margins, period, hour_band, expected):
    row = margins.margin.loc[period, hour_band]
    assert list(row[["Bengaluru", "Mumbai", "Gurugram", "Hyderabad", "all"]]) == expected
