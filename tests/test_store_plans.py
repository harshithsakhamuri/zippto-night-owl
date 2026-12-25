"""Checks on the store plans. Expected figures come from a separate pandas pass over the raw file, not from the SQL."""
import pandas as pd
import pytest


@pytest.fixture(scope="session")
def plans(out):
    return pd.read_csv(out / "store_plans.csv").set_index(["fee", "city", "stores_open"])


def test_one_row_per_fee_city_and_number_of_stores(plans):
    assert len(plans) == plans.index.nunique() == 2 * 4 * 4


def test_all_stores_open_with_the_fee_as_it_was_gives_the_margin_table(plans):
    as_it_ran = plans.loc["Free for half the users"].xs(4, level="stores_open")
    assert as_it_ran.orders_stay.sum() == 29_343
    assert round((as_it_ran.margin_stay - as_it_ran.store_cost).sum() / 29_343, 2) == -21.52
    assert round((as_it_ran.margin_stay - as_it_ran.store_cost - as_it_ran.refund_loss_stay).sum() / 29_343, 2) == -24.36
    assert as_it_ran.store_nights.sum() == 896


@pytest.mark.parametrize("city,stores_open,expected", [
    # orders, margin before store cost and refund loss: each for the open stores, then for the closed ones
    ("Bengaluru", 3, [7184.0, 2368.4, 444017.35, 146612.85, 21401.42, 7388.38]),
    ("Mumbai", 3, [6249.8, 1970.7, 384609.25, 124505.00, 18060.77, 6383.74]),
    ("Gurugram", 1, [1183.2, 3543.5, 73601.18, 215096.55, 3144.31, 11137.71]),
    ("Hyderabad", 4, [4809.4, 0, 304328.90, 0, 10476.11, 0]),
])
def test_if_everyone_paid_the_fee(plans, city, stores_open, expected):
    assert plans.loc[("Rs 25 for all", city, stores_open)].tolist()[:8] == [*expected, 56 * stores_open, 2300 * 56 * stores_open]


def test_spread_of_a_plan(plans):
    # From redrawing the control users of the two cities 2,000 times: 95% of the results lay within about 36,000 of the total.
    six_stores = plans.loc["Rs 25 for all"].loc[[("Bengaluru", 3), ("Mumbai", 3)]]
    assert 1.96 * six_stores.variance_stay.sum() ** 0.5 == pytest.approx(36_000, rel=0.05)


def test_orders_a_store_needs_a_night_once_everyone_pays(plans):
    all_stores = plans.loc["Rs 25 for all"].xs(4, level="stores_open")
    assert all_stores.orders_per_store_night.to_dict() == {"Bengaluru": 42.6, "Mumbai": 36.7, "Gurugram": 21.1, "Hyderabad": 21.5}
    assert all_stores.orders_needed.to_dict() == {"Bengaluru": 39.1, "Mumbai": 39.0, "Gurugram": 39.6, "Hyderabad": 37.6}


def test_how_much_of_the_store_cost_must_stop(out):
    # orders that move %, result of the six-store plan, of the fee alone, then the cost to save %: to break even, to beat the fee alone
    assert pd.read_csv(out / "closing_risk.csv").values.tolist() == [
        [0, 16_364, -446_021, 98.7, 64.1],
        [50, 145_037, -446_021, 88.7, 54.1],
        [100, 273_710, -446_021, 78.7, 44.1],
    ]


def test_day_margin_at_risk_where_nights_close(out):
    # night customers, their day margin, and what nights would make there with the fee for all and 4 stores; both after refunds
    assert pd.read_csv(out / "night_customers.csv").values.tolist() == [
        ["Bengaluru", 3_089, 1_005_886, 46_640],
        ["Gurugram", 1_583, 492_338, -240_784],
        ["Hyderabad", 1_560, 492_098, -221_347],
        ["Mumbai", 2_736, 931_460, -30_530],
    ]


def test_night_customers_do_not_stick_to_one_store(out):
    assert pd.read_csv(out / "store_choice.csv").values.tolist() == [[20375, 25.07]]


def test_who_pays_for_refunds_and_discounts(out):
    # after refunds: the fee alone, then six stores when none, half or all orders of the closed stores move
    assert pd.read_csv(out / "who_pays.csv").values.tolist() == [
        [1, "22% of both, as in the cost sheet", -446_021, 16_364, 145_037, 273_710],
        [2, "refunds in full", -722_540, -123_547, -19_288, 84_970],
        [3, "discounts in full", -679_741, -99_709, 11_863, 123_435],
        [4, "both in full", -956_259, -239_621, -152_463, -65_305],
    ]
