"""Checks on the dashboard. Expected figures come from a separate pandas pass over the raw file, not from the SQL."""
import json
import re
import tomllib
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from streamlit.runtime.context import ContextProxy, StreamlitTheme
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
    committed = duckdb.read_parquet(ROOT / "data/clean/dashboard.parquet").df()
    pd.testing.assert_frame_equal(committed, duckdb.read_parquet(out / "dashboard.parquet").df())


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
    assert everyone[1] == ["night orders per user", 0.7467, 0.6501, 0.0966, 0.0670, 0.1262, 14.85, 0, 6.51]
    app.pills(key="city").select("Gurugram").run()
    assert str(table(app, "effects")) == str(everyone)  # as text, because an empty lift is not equal to itself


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
    assert len(app.dataframe) > 8  # also the tables of the tabs that do not use the filters
    for shown in [*app.dataframe, groups]:
        config = json.loads(shown.proto.columns)
        assert all(config.get(column, {}).get("label") for column in shown.value.columns), list(shown.value.columns)


def cards(app):
    """The words and numbers of the large figures, in page order."""
    assert not app.exception
    found = []
    for html in app.get("html"):
        found += re.findall(r'<div class="figure [^>]*>([^<]*)<strong>(.*?)</strong>(.*?)</div>', html.proto.body)
    return {above: (number, below) for above, number, below in found}


def test_on_time_card_gives_the_share_within_10_minutes(app):
    night, day = (tile.help for tile in app.metric if tile.label == "On-time")
    assert "Within 10 minutes: 28.35% of these night orders." in night
    assert "Within 10 minutes: 66.58% of these day orders." in day


def test_plan_starts_with_the_fee_for_all_and_three_stores_in_two_cities(app):
    shown = cards(app)
    assert shown["Nights as they ran, 16 stores"] == ("Rs -631,513", "over 8 weeks. After refunds Rs -714,893")
    assert shown["Nights with this plan"] == ("Rs 191,386", "over 8 weeks. After refunds Rs 145,037, 95% interval 106,382 to 183,693")
    assert shown["This plan if no order moves"] == ("Rs 55,827", "over 8 weeks. After refunds Rs 16,364, 95% interval -18,825 to 51,554")
    assert shown["What could fix it"][0] == "Rs 145,037"


def test_plan_follows_the_fee_the_stores_and_the_share_that_moves(app):
    app.segmented_control(key="plan_Gurugram").set_value(1)
    app.segmented_control(key="plan_Hyderabad").set_value(1)
    app.slider(key="plan_moved").set_value(100).run()
    assert cards(app)["Nights with this plan"][0] == "Rs 662,371"
    assert "After refunds Rs 584,379" in cards(app)["Nights with this plan"][1]
    app.segmented_control(key="plan_fee").set_value("Free for half the users")
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        app.segmented_control(key=f"plan_{city}").set_value(4)
    app.run()
    assert cards(app)["Nights with this plan"][0] == cards(app)["Nights as they ran, 16 stores"][0]


def test_plan_pays_for_the_store_cost_that_does_not_stop(app):
    # 10 closed stores x 56 nights x Rs 2,300 = Rs 1,288,000, so each 10% that stays costs Rs 128,800
    assert any("at least 89% of the cost" in text.value for text in app.caption)
    app.slider(key="plan_saved").set_value(90).run()
    assert "After refunds Rs 16,237" in cards(app)["Nights with this plan"][1]
    app.slider(key="plan_saved").set_value(0)
    for city in ["Bengaluru", "Mumbai"]:
        app.segmented_control(key=f"plan_{city}").set_value(0)
    app.run()
    assert cards(app)["Nights with this plan"][0] == "Rs -2,060,800"
    assert any("at least 100% of the cost" in text.value for text in app.caption)


def test_orders_needed_cover_the_refunds_too(app):
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        app.segmented_control(key=f"plan_{city}").set_value(4)
    app.run()
    plan = next(shown.value for shown in app.dataframe if "break_even" in shown.value.columns)
    assert plan.set_index("city").break_even.to_dict() == {"Bengaluru": 39.1, "Gurugram": 39.6, "Hyderabad": 37.6, "Mumbai": 39.0}


def test_plan_with_every_store_closed_makes_and_loses_nothing(app):
    app.segmented_control(key="plan_Bengaluru").set_value(0)
    app.segmented_control(key="plan_Mumbai").set_value(0).run()
    assert cards(app)["Nights with this plan"] == ("Rs 0", "over 8 weeks. After refunds Rs 0")


def test_overview_splits_a_night_order_and_follows_the_filters(app):
    number, below = cards(app)["A night order earns"]
    assert number == "Rs 113.71" and below.startswith("and costs Rs 135.23")
    app.pills(key="city").select("Gurugram").run()
    assert cards(app)["A night order earns"][0] == "Rs 112.68"
    assert cards(app)["What could fix it"][0] == "Rs 145,037"
    assert cards(app)["Free night delivery cost"][0] == "Rs 263,248"


def test_experiment_says_the_lift_faded_and_what_it_cost(app):
    number, below = cards(app)["In all, free delivery cost about"]
    assert number == "Rs 263,248" and below.endswith("95% interval 227,844 to 298,651")
    assert any("31.90% in weeks 1 and 2, 3.67% in weeks 7 and 8" in text.value for text in app.markdown)


def test_forecast_of_a_city(app):
    assert any("About 3,570 orders a week, 14,280 in all" in text.value for text in app.caption)
    app.segmented_control(key="forecast_city").set_value("Mumbai").run()
    assert not app.exception
    assert any("About 1,105 orders a week, 4,420 in all" in text.value for text in app.caption)


def test_answers_tab_shows_all_12_with_their_queries(app):
    labels = [expander.label for expander in app.expander if expander.label[0].isdigit()]
    assert [label.split(".")[0] for label in labels] == [str(number) for number in range(1, 13)]
    assert labels[5].endswith("**night -21.52; day 97.17**")
    assert any("select count(*) from orders;" in code.value for code in app.code)


def test_header_links_to_the_report_and_the_memo(app):
    links = [link.proto.url for link in app.get("link_button")]
    assert [Path(link).name for link in links] == ["report.pdf", "cfo_memo.pdf"]
    assert all((ROOT / "report" / Path(link).name).exists() for link in links)


def test_ask_answers_the_first_question(app):
    text = [line.value for line in app.markdown]
    assert "**Night:** lowest Hyderabad (Rs -52.14), highest Bengaluru (Rs -1.77)." in text
    assert "**Day:** lowest Bengaluru (Rs 96.98), highest Gurugram (Rs 97.63)." in text


def test_ask_ignores_the_filters_and_shows_one_number_per_period(app):
    app.pills(key="city").select("Gurugram")
    app.text_input(key="question").set_value("aov at night vs day").run()
    assert cards(app)["Night"] == ("Rs 475.08", "average order value")
    assert cards(app)["Day"] == ("Rs 575.30", "average order value")


def test_the_most_money_lost_is_a_total_not_an_average(app):
    app.text_input(key="question").set_value("Which city loses the most money at night?").run()
    assert "**Night:** lowest Gurugram (Rs -265,380), highest Bengaluru (Rs -17,816)." in [line.value for line in app.markdown]


def test_ask_examples_can_be_clicked(app):
    app.button(key="ask_Night orders by week in Mumbai").click().run()
    assert "**Night:** lowest Week 5 (1,062), highest Week 1 (1,220)." in [line.value for line in app.markdown]


@pytest.mark.parametrize("question,reply", [
    ("What is the refund rate?", "**This box cannot answer that.**"),
    ("Orders in week 9", "**No orders match that question.**"),
])
def test_ask_says_so_when_it_has_no_answer(app, question, reply):
    app.text_input(key="question").set_value(question).run()
    assert not app.exception
    assert reply in [line.value for line in app.markdown]


def test_ask_answers_a_follow_up(app):
    app.text_input(key="question").set_value("Night orders by week in Mumbai").run()
    app.text_input(key="question").set_value("what about Hyderabad?").run()
    assert any("Read as: Orders by week, for night, Hyderabad." in text.value for text in app.caption)
    app.text_input(key="question").set_value("nonsense").run()
    app.text_input(key="question").set_value("only week 8").run()
    assert any("Read as: Orders by night and day, for night, Hyderabad, Week 8." in text.value for text in app.caption)


def test_repeat_rate_is_shown_next_to_chance(app):
    assert cards(app)["Ordered 2 or more times"][0] == "85.72%"
    assert cards(app)["Expected by chance"][0] == "85.68%"


def colours(app):
    """Every colour the page sets itself, in its charts and in its HTML."""
    assert not app.exception
    page = [chart.proto.spec for chart in app.get("vega_lite_chart")] + [html.proto.body for html in app.get("html") if "<style>" not in html.proto.body]
    return set(re.findall("#[0-9a-f]{6}", " ".join(page)))


def test_light_theme_changes_the_colours_but_no_figure(app, monkeypatch):
    monkeypatch.setattr(ContextProxy, "theme", StreamlitTheme({"type": "light"}))
    light = AppTest.from_file(ROOT / "app.py", default_timeout=30).run()
    assert tiles(light) == tiles(app)
    assert {"#a78bfa", "#a9f23c", "#f2f2f2"} <= colours(app)
    assert not colours(light) & colours(app)


def test_theme_button_offers_the_other_theme(app, monkeypatch):
    def button(page):
        return next(html.proto.body for html in page.get("html") if 'class="theme"' in html.proto.body)

    assert 'data-theme="Light"' in button(app)
    monkeypatch.setattr(ContextProxy, "theme", StreamlitTheme({"type": "light"}))
    assert 'data-theme="Dark"' in button(AppTest.from_file(ROOT / "app.py", default_timeout=30).run())


def test_text_can_be_read_in_both_themes():
    def brightness(colour):
        parts = [int(colour[place : place + 2], 16) / 255 for place in (1, 3, 5)]
        return sum(weight * (part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4) for weight, part in zip([0.2126, 0.7152, 0.0722], parts))

    theme = tomllib.loads((ROOT / ".streamlit/config.toml").read_text())["theme"]
    assert theme["light"].keys() == theme["dark"].keys()
    for name in ["light", "dark"]:
        for text in ["textColor", "violetTextColor", "greenTextColor", "redTextColor"]:
            for background in ["backgroundColor", "secondaryBackgroundColor"]:
                darker, brighter = sorted([brightness(theme[name][text]), brightness(theme[name][background])])
                assert (brighter + 0.05) / (darker + 0.05) >= 4.5, (name, text, background)
