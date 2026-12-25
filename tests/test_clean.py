"""Checks on the cleaned data. Expected counts come from a separate pandas pass over the raw file, not from the SQL."""
import duckdb
import pandas as pd
import pytest


@pytest.fixture(scope="session")
def orders(out):
    return duckdb.read_parquet(out / "orders.parquet").df()


@pytest.fixture(scope="session")
def quality(out):
    return pd.read_csv(out / "data_quality.csv").set_index("issue")


def test_one_row_per_delivered_order(orders):
    assert len(orders) == 316_981
    assert orders.order_id.is_unique


def test_only_four_cities(orders):
    assert set(orders.city) == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}


def test_no_test_orders(orders):
    assert "C_TEST_QA" not in set(orders.customer_id)


def test_utc_stamp_is_shifted_to_ist(orders):
    # raw stamp is 2026-09-27T18:32:52Z: an evening before launch unless it is shifted
    row = orders.set_index("order_id").loc["O0165898"]
    assert str(row.created_ist) == "2026-09-28 00:02:52"
    assert row.is_night


def test_night_order_count(orders):
    assert orders.is_night.sum() == 29_343


def test_no_night_orders_before_launch(orders):
    assert not orders[orders.created_ist < "2026-09-28"].is_night.any()


def test_every_refund_is_attached_to_its_order(orders):
    assert (orders.refund_amount > 0).sum() == 10_005


def test_orders_without_a_refund_have_zero(orders):
    assert (orders.refund_amount == 0).sum() == 306_976


@pytest.mark.parametrize("issue,affected,before,after", [
    ("UTC timestamps mixed with IST", 102_224, 340_249, 340_249),
    ("city spelled 13 ways", 102_359, 340_249, 340_249),
    ("duplicate rows", 3_702, 340_249, 336_547),
    ("test orders", 900, 336_547, 335_647),
    ("cancelled orders", 8_661, 335_647, 326_986),
    ("refunds as negative rows", 10_005, 326_986, 316_981),
    ("refund dated in the other day/night period", 4_303, 316_981, 316_981),
])
def test_data_quality_table(quality, issue, affected, before, after):
    row = quality.loc[issue]
    assert (row.rows_affected, row.rows_before, row.rows_after) == (affected, before, after)


def test_every_issue_has_a_fix(quality):
    assert quality.fix.notna().all()


def test_the_fixes_hold_for_every_row(out):
    checks = pd.read_csv(out / "cleaning_checks.csv").set_index("line")
    assert checks.rows_checked.tolist() == checks.rows_passed.tolist() == [1_547, 10_005, 3_702, 29_343]


@pytest.mark.parametrize("line,expected", [
    # delivered orders, night orders before launch and since, night share %, margin per night order
    (1, ["None, as published", 316_981, 0, 29_343, 16.89, -21.52]),
    (2, ["UTC times read as IST", 316_981, 3_413, 23_876, 13.76, -34.11]),
    (3, ["Duplicate rows kept", 320_442, 0, 29_673, 16.90, -20.73]),
    (4, ["Only identical rows removed", 319_394, 0, 29_565, 16.89, -20.99]),
    (5, ["Test orders kept", 317_851, 0, 29_422, 16.89, -21.61]),
    (6, ["Cancelled orders kept", 325_642, 0, 30_596, 17.12, -18.67]),
    (7, ["23 November, which has only refunds, counted as a night", 316_981, 0, 29_343, 16.89, -22.78]),
])
def test_what_each_cleaning_mistake_would_have_done(out, line, expected):
    assert pd.read_csv(out / "cleaning_mistakes.csv").set_index("line").loc[line].tolist() == expected
