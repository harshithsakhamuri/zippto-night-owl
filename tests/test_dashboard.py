"""Checks on the dashboard. Expected figures come from a separate pandas pass over the raw file, not from the SQL."""
import json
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


def table(app, name):
    assert not app.exception
    # position on the page; the drill-down shows its orders in place of its groups
    position = {"steps": 1, "drill_down": 2, "orders": 2, "effects": 3}[name]
    return app.dataframe[position].value.values.tolist()


def messages(app):
    return [text.value for text in app.markdown if text.value.startswith("**No ")]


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
    app.pills(key="city").select("Gurugram").run()
    assert tiles(app) == [
        "5,239", "Rs 2.47M", "Rs 471.39", "Rs -50.65", "85.85%", "79.92%",
        "25,770", "Rs 14.88M", "Rs 577.50", "Rs 97.63", "79.87%", "66.20%",
    ]


def test_hour_band_filter_leaves_day_empty(app):
    app.pills(key="hour_band").select("00:00-02:00").run()
    assert tiles(app) == ["21,077", "Rs 10.01M", "Rs 474.73", "Rs -21.49", "73.42%", "80.59%"]
    assert messages(app) == ["**No day orders in this selection.**"]


def test_all_four_filters_together(app):
    app.pills(key="city").select("Gurugram")
    app.pills(key="hour_band").select("00:00-02:00").select("02:00-04:00").select("12:00-17:00")
    app.slider(key="weeks").set_value((5, 8))
    app.pills(key="experiment_group").select("control")
    app.run()
    assert tiles(app)[:6] == ["1,194", "Rs 0.56M", "Rs 471.90", "Rs -39.14", "56.72%", "79.23%"]


def test_drill_down_starts_with_the_cities(app):
    # orders, GMV, average order value, margin before and after store cost, repeat rate, on-time
    assert table(app, "drill_down") == [
        ["Bengaluru", 10070, 4806626.25, 477.32, 49.39, -1.77, 85.95, 80.26],
        ["Gurugram", 5239, 2469618.56, 471.39, 47.68, -50.65, 85.85, 79.92],
        ["Hyderabad", 5061, 2420228.80, 478.21, 49.65, -52.14, 84.68, 80.08],
        ["Mumbai", 8973, 4243680.65, 472.94, 48.01, -9.41, 85.96, 80.73],
    ]


def test_drill_down_from_city_to_store_to_hour_to_orders(app):
    app.selectbox(key="drill_city").select("Hyderabad").run()
    assert table(app, "drill_down") == [
        ["SHYD00", 1260, 591525.36, 469.46, 48.40, -53.82, 33.22, 78.57],
        ["SHYD01", 1263, 603621.90, 477.93, 49.67, -52.31, 33.45, 79.89],
        ["SHYD02", 1240, 594102.40, 479.11, 49.82, -54.05, 36.95, 81.13],
        ["SHYD03", 1298, 630979.14, 486.12, 50.70, -48.53, 34.89, 80.74],
    ]
    app.selectbox(key="drill_store_id").select("SHYD00").run()
    assert table(app, "drill_down") == [
        ["00:00", 550, 260809.27, 474.20, 49.71, -52.36, 16.70, 78.91],
        ["01:00", 367, 168255.22, 458.46, 45.25, -57.69, 10.27, 77.11],
        ["02:00", 238, 113399.68, 476.47, 50.98, -50.83, 7.27, 79.41],
        ["03:00", 105, 49061.19, 467.25, 46.68, -54.73, 2.94, 80.00],
    ]
    app.selectbox(key="drill_hour").select("03:00").run()
    orders = table(app, "orders")
    assert len(orders) == 105
    assert orders[0][0] == "O0167899"


def test_drill_down_follows_the_filters(app):
    app.selectbox(key="drill_city").select("Hyderabad").run()
    app.pills(key="city").select("Gurugram").run()
    assert [row[:2] for row in table(app, "drill_down")] == [["Gurugram", 5239]]


def test_drill_down_can_show_day_orders(app):
    app.radio(key="drill_period").set_value("day").run()
    assert sum(row[1] for row in table(app, "drill_down")) == 144_383


def test_drill_down_says_when_there_is_nothing_to_show(app):
    app.pills(key="hour_band").select("12:00-17:00").run()
    assert messages(app) == ["**No night orders in this selection.**"] * 2  # one for the tiles, one here


def test_margin_steps_follow_the_filters(app):
    assert [row[1:] for row in table(app, "steps")] == [
        [475.08, 575.30], [10.84, 11.73], [11.58, 15.00], [113.71, 138.99], [58.00, 34.81],
        [7.00, 7.00], [48.71, 97.17], [70.23, 0.00], [-21.52, 97.17],
    ]
    app.pills(key="city").select("Gurugram")
    app.slider(key="weeks").set_value((5, 8))
    app.run()
    night = [row[1] for row in table(app, "steps")]
    assert night[:3] + night[4:] == [471.67, 11.26, 11.63, 58.00, 7.00, 47.92, 100.35, -52.43]


def test_experiment_ignores_the_filters(app):
    everyone = table(app, "effects")
    assert everyone[1] == ["night orders per user", 0.7467, 0.6501, 0.0966, 0.0670, 0.1262, 14.85, 0]
    app.pills(key="city").select("Gurugram").run()
    assert table(app, "effects") == everyone


def test_all_and_the_other_chips_replace_each_other(app):
    city = app.pills(key="city")
    assert city.value == ["All"]
    assert city.select("Gurugram").run().pills(key="city").value == ["Gurugram"]
    assert app.pills(key="city").select("Mumbai").run().pills(key="city").value == ["Gurugram", "Mumbai"]
    assert app.pills(key="city").select("All").run().pills(key="city").value == ["All"]
    assert app.pills(key="city").unselect("All").run().pills(key="city").value == ["All"]


def test_reset_clears_every_filter(app):
    everything = tiles(app)
    app.pills(key="city").select("Gurugram")
    app.pills(key="hour_band").select("12:00-17:00")
    app.pills(key="experiment_group").select("control")
    app.slider(key="weeks").set_value((5, 8))
    app.run()
    assert tiles(app) != everything
    app.button(key="reset_tiles_night").click().run()
    assert tiles(app) == everything


def test_night_hour_cards_show_the_margin_before_store_cost(app):
    app.button(key="card_Hyderabad").click().run()
    app.button(key="card_SHYD00").click().run()
    assert any("Rs 49.71 before store cost" in html.proto.body for html in app.get("html"))


def test_clicking_cards_drills_down_to_the_orders(app):
    for name in ["Hyderabad", "SHYD00", "03:00"]:
        app.button(key=f"card_{name}").click().run()
    assert len(table(app, "orders")) == 105


# orders, GMV, average order value, margin per order, repeat rate (a note), on-time: last week picked against the first,
# worked out in pandas from dashboard.parquet
def test_change_between_the_first_and_last_week(app):
    assert [tile.delta for tile in app.metric] == [
        "-10.34%", "-8.74%", "+1.78%", "-3.77 Rs", "all weeks together", "-0.84 pts",
        "-0.40%", "-0.67%", "-0.27%", "-0.40 Rs", "all weeks together", "-0.22 pts",
    ]
    app.slider(key="weeks").set_value((3, 3)).run()
    assert [tile.delta for tile in app.metric] == [""] * 12


@pytest.mark.parametrize("metric", ["margin", "orders", "gmv", "order_value", "on_time"])
def test_every_weekly_metric_can_be_shown(app, metric):
    app.segmented_control(key="trend").set_value(metric).run()
    assert not app.exception


def test_every_column_has_a_label(app):
    app.selectbox(key="drill_city").select("Hyderabad").run()
    app.selectbox(key="drill_store_id").select("SHYD00").run()
    groups = app.dataframe[2]
    app.selectbox(key="drill_hour").select("03:00").run()
    for shown in [*app.dataframe, groups]:
        config = json.loads(shown.proto.columns)
        assert all(config.get(column, {}).get("label") for column in shown.value.columns), list(shown.value.columns)
