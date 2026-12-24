"""Checks on the dashboard. Expected figures come from a separate pandas pass over the raw file, not from the SQL."""
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).parent.parent


@pytest.fixture
def app():
    return AppTest.from_file(ROOT / "app.py", default_timeout=30).run()


def tiles(app):
    assert not app.exception
    return [tile.value for tile in app.metric]


def test_dashboard_file_is_the_latest_build(out):
    committed = pd.read_parquet(ROOT / "data/clean/dashboard.parquet")
    pd.testing.assert_frame_equal(committed, pd.read_parquet(out / "dashboard.parquet"))


# orders, GMV, average order value, margin per order, repeat rate, on-time: first night, then day
def test_tiles_without_filters_match_the_answers(app):
    assert tiles(app) == [
        "29,343", "Rs 13.94M", "Rs 475.08", "Rs -21.52", "85.72%", "80.31%",
        "144,383", "Rs 83.06M", "Rs 575.30", "Rs 97.17", "80.20%", "66.58%",
    ]


def test_city_filter(app):
    app.multiselect(key="city").select("Gurugram").run()
    assert tiles(app) == [
        "5,239", "Rs 2.47M", "Rs 471.39", "Rs -50.65", "85.85%", "79.92%",
        "25,770", "Rs 14.88M", "Rs 577.50", "Rs 97.63", "79.87%", "66.20%",
    ]


def test_hour_band_filter_leaves_day_empty(app):
    app.multiselect(key="hour_band").select("00:00-02:00").run()
    assert tiles(app) == ["21,077", "Rs 10.01M", "Rs 474.73", "Rs -21.49", "73.42%", "80.59%"]
    assert "No day orders" in app.info[0].value


def test_all_four_filters_together(app):
    app.multiselect(key="city").select("Gurugram")
    app.multiselect(key="hour_band").select("00:00-02:00").select("02:00-04:00").select("12:00-17:00")
    app.slider(key="weeks").set_value((5, 8))
    app.multiselect(key="experiment_group").select("control")
    app.run()
    assert tiles(app)[:6] == ["1,194", "Rs 0.56M", "Rs 471.90", "Rs -39.14", "56.72%", "79.23%"]
