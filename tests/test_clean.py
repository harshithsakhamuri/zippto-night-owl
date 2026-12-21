"""Checks on the cleaned data. Expected counts come from a separate pandas pass over the raw file, not from the SQL."""
import pandas as pd
import pytest

import build


@pytest.fixture(scope="session")
def out(tmp_path_factory):
    folder = tmp_path_factory.mktemp("build") / "clean"  # not created yet, as in a fresh clone
    build.build(folder)
    return folder


@pytest.fixture(scope="session")
def orders(out):
    return pd.read_parquet(out / "orders.parquet")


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
