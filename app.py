"""Zippto Night Owl dashboard: streamlit run app.py"""
from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent
DATA = ROOT / "data/clean"
ORDERS = DATA / "dashboard.parquet"
PERIODS = {"night": "Night, 00:00-04:00", "day": "Day, 04:00-24:00"}
LEVELS = {"city": "City", "store_id": "Store", "hour": "Hour"}
STEPS = {
    "gmv": "GMV",
    "discount": "Discount",
    "delivery_fee": "Delivery fee",
    "net_revenue": "Net revenue",
    "rider_cost": "Rider cost",
    "packaging": "Packaging",
    "margin_before_store": "Margin before night store cost",
    "store_cost": "Night store cost",
    "margin": "Contribution margin",
}
TRENDS = {
    "margin": "Margin per order, Rs",
    "orders": "Orders",
    "gmv": "GMV, Rs",
    "order_value": "Average order value, Rs",
    "on_time": "On-time, %",
}
COLOURS = {"night": "#3d4fd1", "day": "#d9730d"}


def number(label, decimals=2):
    return st.column_config.NumberColumn(label, format=f"%,.{decimals}f")


# The heading of every column in every table on the page.
COLUMNS = LEVELS | {
    "step": "Step",
    "night": number("Night"),
    "day": number("Day"),
    "week": "Week",
    "period": "Period",
    "orders": number("Orders", 0),
    "order_id": "Order",
    "created_ist": st.column_config.DatetimeColumn("Placed at, IST", format="D MMM YYYY, HH:mm"),
    "customer_id": "Customer",
    "gmv": number("GMV, Rs"),
    "discount": number("Discount, Rs"),
    "delivery_fee": number("Delivery fee, Rs"),
    "order_value": number("Average order value, Rs"),
    "margin_before_store": number("Margin before store cost, Rs"),
    "store_cost": number("Store cost, Rs"),
    "margin": number("Margin, Rs"),
    "repeat_rate": number("Repeat rate, %"),
    "on_time": "On-time",
    "metric": "Metric",
    "free_delivery": number("Free delivery", 4),
    "control": number("Control", 4),
    "difference": number("Difference", 4),
    "ci_low": number("95% interval, low", 4),
    "ci_high": number("95% interval, high", 4),
    "lift_pct": number("Lift, %"),
    "p_value": number("p-value", 4),
}

st.set_page_config("Zippto Night Owl", page_icon=":owl:", layout="wide")
st.html(ROOT / "style.css")
st.title("Do midnight-to-4 AM orders make or lose money?")
st.caption("Delivered orders from 28 September to 22 November 2026, the 8 weeks since night delivery launched. Times are IST.")
top = st.container()  # filled further down, once the filters are known

con = duckdb.connect()


def show(table, name):
    st.dataframe(table, hide_index=True, column_config=COLUMNS)
    st.download_button("Download as CSV", table.to_csv(index=False), f"zippto_{name}.csv", key=f"download_{name}", icon=":material/download:", on_click="ignore")


def figure(above, number, below, style=""):
    return f'<div class="figure {style}">{above}<strong>{number}</strong>{below}</div>'


def all_or_some(column):
    """The last chip clicked decides: All clears the others, and any other chip clears All."""
    picked = st.session_state[column]
    if not picked or picked[-1] == "All":
        st.session_state[column] = ["All"]
    else:
        st.session_state[column] = [value for value in picked if value != "All"]


def pick(label, column, **options):
    """Show a filter and return the values to include."""
    everything = [value for (value,) in con.execute(f"select distinct {column} from '{ORDERS}' order by 1").fetchall()]
    st.session_state.setdefault(column, ["All"])
    picked = st.pills(label, ["All", *everything], selection_mode="multi", key=column, wrap=True, on_change=all_or_some, args=[column], **options)
    return everything if picked == ["All"] else picked


def reset_filters():
    st.session_state.update(city=["All"], hour_band=["All"], experiment_group=["All"], weeks=(1, 8))


def nothing_to_show(period, place):
    with st.container(key=f"panel_empty_{place}", horizontal_alignment="center"):
        st.markdown(f"**No {period} orders in this selection.**")
        st.caption("The filters at the top leave none.")
        st.button("Reset filters", key=f"reset_{place}", type="primary", on_click=reset_filters)


st.session_state.setdefault("weeks", (1, 8))
with st.container(key="filters"):
    left, right = st.columns([3, 2], gap="large")
    with left:
        cities = pick("City", "city")
        hour_bands = pick("Hour band", "hour_band")
    with right:
        groups = pick("Experiment group", "experiment_group", format_func={"All": "All", "control": "Control", "free_delivery": "Free delivery"}.get)
        first_week, last_week = st.slider("Weeks since launch", 1, 8, key="weeks")
        st.button("Reset filters", key="reset", icon=":material/restart_alt:", on_click=reset_filters)

# Everything below reads this table, so every figure on the page follows the filters.
con.execute(
    f"""
    create table picked as
    select *, strftime(created_ist, '%H:00') as hour from '{ORDERS}'
    where city in $cities and hour_band in $hour_bands and experiment_group in $groups
        and week between $first_week and $last_week
    """,
    {"cities": cities, "hour_bands": hour_bands, "groups": groups, "first_week": first_week, "last_week": last_week},
)


def measures(column, table):
    """The six metrics, plus the margin before store cost, for each value of a column."""
    return con.execute(
        f"""
        select
            {column},
            count(*) as orders,
            round(sum(gmv), 2) as gmv,
            round(avg(gmv), 2) as order_value,
            round(avg(margin_before_store), 2) as margin_before_store,
            round(avg(margin), 2) as margin,
            round(100 * count(distinct customer_id) filter (customer_orders >= 2) / count(distinct customer_id), 2) as repeat_rate,
            round(100 * avg(on_time::int), 2) as on_time
        from (select *, count(*) over (partition by {column}, customer_id) as customer_orders from {table})
        group by {column}
        order by {column}
        """
    ).df()


periods = measures("period", "picked").set_index("period")
con.execute(
    """
    create table weekly as
    select
        week,
        period,
        count(*) as orders,
        round(sum(gmv), 2) as gmv,
        round(avg(gmv), 2) as order_value,
        round(avg(margin), 2) as margin,
        round(100 * avg(on_time::int), 2) as on_time
    from picked
    group by week, period
    """
)
weekly = con.execute("from weekly order by week, period desc").df()
# From the first to the last week of the selection: in % for the sizes, as a plain difference for margin and on-time.
changes = con.execute(
    """
    select
        period,
        min(week) as first_week,
        max(week) as last_week,
        100 * (arg_max(orders, week) / arg_min(orders, week) - 1) as orders,
        100 * (arg_max(gmv, week) / arg_min(gmv, week) - 1) as gmv,
        100 * (arg_max(order_value, week) / arg_min(order_value, week) - 1) as order_value,
        arg_max(margin, week) - arg_min(margin, week) as margin,
        arg_max(on_time, week) - arg_min(on_time, week) as on_time
    from weekly
    group by period
    """
).df().set_index("period")

halves = ""
for period, heading in PERIODS.items():
    st.subheader(heading)
    if period not in periods.index:
        nothing_to_show(period, f"tiles_{period}")
        continue
    row, change, trend = periods.loc[period], changes.loc[period], weekly[weekly.period == period]
    halves += figure(heading, f'Rs <b data-value="{row.margin:.2f}">{row.margin:.2f}</b>', f"margin per order, {row.orders:,.0f} orders", period)
    with st.container(key=f"tiles_{period}", horizontal=True):
        for label, column, value, unit, note in [
            ("Orders", "orders", f"{row.orders:,.0f}", "%", None),
            ("GMV", "gmv", f"Rs {row.gmv / 1e6:.2f}M", "%", "Order value before discounts and refunds."),
            ("Average order value", "order_value", f"Rs {row.order_value:.2f}", "%", None),
            ("Margin per order", "margin", f"Rs {row.margin:.2f}", " Rs", "After rider, packaging and night store cost."),
            ("Repeat rate", None, f"{row.repeat_rate:.2f}%", None, f"Customers with a {period} order in this selection who placed 2 or more. It has no weekly line, because repeat orders build up over all the weeks."),
            ("On-time", "on_time", f"{row.on_time:.2f}%", " pts", "Promised within 15 minutes at night and 10 by day."),
        ]:
            extras = {}
            if len(trend) > 1 and column is None:
                extras = {"delta": "all weeks together", "delta_color": "off", "delta_arrow": "off"}
            elif len(trend) > 1:
                extras = {
                    "delta": f"{change[column]:+.2f}{unit}",
                    "delta_description": f"wk {change.first_week:.0f}-{change.last_week:.0f}",
                    "chart_data": trend[column],
                    "chart_type": "area",
                }
            st.metric(label, value, help=note, height="stretch", border=True, **extras)
top.html(f'<div class="halves">{halves}</div><script>{(ROOT / "count_up.js").read_text()}</script>', unsafe_allow_javascript=True)

week_tab, margin_tab, drill_tab, experiment_tab = st.tabs(["By week", "Margin build-up", "Drill-down", "Experiment"])

with week_tab:
    with st.container(key="panel_week"):
        column = st.segmented_control("Metric to show", list(TRENDS), format_func=TRENDS.get, default="margin", required=True, key="trend")
        week_axis = alt.X("week:O", title="Week since launch", axis=alt.Axis(labelAngle=0))
        lines = alt.Chart(weekly).mark_line(point={"size": 70}, strokeWidth=2.5).encode(
            x=week_axis,
            y=alt.Y(column, title=None),
            color=alt.Color("period", scale=alt.Scale(domain=list(COLOURS), range=list(COLOURS.values())), legend=alt.Legend(title=None, orient="top", labelExpr="datum.label == 'night' ? 'Night' : 'Day'")),
        )
        # An invisible block over each week, so that pointing anywhere near a week shows its night and day value.
        both = weekly.pivot(index="week", columns="period", values=column).reset_index()
        blocks = alt.Chart(both).mark_rect(opacity=0).encode(
            x=week_axis,
            tooltip=[alt.Tooltip("week", title="Week")] + [alt.Tooltip(period, title=period.capitalize(), format=",") for period in both.columns[1:]],
        )
        zero = alt.Chart().mark_rule(color="#5c6286").encode(y=alt.datum(0))
        st.altair_chart(lines + zero + blocks, height=340)
    with st.expander("The weekly figures as a table"):
        show(weekly, "by_week")

with margin_tab:
    steps = con.execute(f"select period, round(avg(columns({list(STEPS)})), 2) from picked group by period order by period desc").df()
    with st.container(key="panel_steps"):
        st.subheader("From net revenue to margin, Rs per order")
        for place, (_, row) in zip(st.columns(len(steps), gap="large"), steps.iterrows()):
            # Every cost starts where the bar above it ended. The last bar is what is left.
            after_rider = row.net_revenue - row.rider_cost
            bars = pd.DataFrame(
                [
                    ("Net revenue", 0, row.net_revenue, row.net_revenue),
                    ("Rider cost", row.net_revenue, after_rider, -row.rider_cost),
                    ("Packaging", after_rider, row.margin_before_store, -row.packaging),
                    ("Night store cost", row.margin_before_store, row.margin, 0 - row.store_cost),
                    ("Margin", 0, row.margin, row.margin),
                ],
                columns=["step", "start", "end", "amount"],
            )
            bars["label_at"] = bars[["start", "end"]].max(axis=1)
            chart = alt.Chart(bars).encode(
                y=alt.Y("step", sort=None, title=None),
                tooltip=[alt.Tooltip("step", title="Step"), alt.Tooltip("amount", title="Rs per order", format="+.2f")],
            )
            place.markdown(f"**{PERIODS[row.period]}**")
            place.altair_chart(
                chart.mark_bar(size=24, cornerRadius=4).encode(
                    x=alt.X("start", title=None, scale=alt.Scale(domain=[-100, 220], nice=False), axis=alt.Axis(tickCount=6)),
                    x2="end",
                    color=alt.condition(alt.FieldOneOfPredicate("step", ["Net revenue", "Margin"]), alt.value(COLOURS[row.period]), alt.value("#9aa0c4")),
                )
                + chart.mark_text(align="left", dx=6, fontSize=13, color="#171b3a").encode(x="label_at", text=alt.Text("amount", format="+.2f")),
                height=260,
            )
        st.caption("Net revenue is 22% of (GMV - discount) plus the delivery fee. Grey bars are costs.")
    with st.expander("Every step from GMV to margin as a table"):
        show(steps.set_index("period").T.rename(STEPS).reset_index(names="step"), "margin_steps")
    with st.container(key="panel_bands"):
        st.subheader("Margin per order by hour band and city, Rs")
        bands = con.execute("select hour_band, city, round(avg(margin), 2) as margin from picked group by hour_band, city").df()
        cells = alt.Chart(bands).encode(
            x=alt.X("city", title=None, axis=alt.Axis(labelAngle=0, orient="top", labelOverlap=False, labelFlush=False, labelFontSize=11)),
            y=alt.Y("hour_band", title=None),
            tooltip=[alt.Tooltip("hour_band", title="Hour band"), alt.Tooltip("city", title="City"), alt.Tooltip("margin", title="Margin, Rs", format=".2f")],
        )
        st.altair_chart(
            cells.mark_rect(stroke="white", strokeWidth=3).encode(
                color=alt.Color("margin", scale=alt.Scale(domain=[-100, 0, 100], range=["#ec8a8a", "#efefef", "#84b9f3"], clamp=True), legend=None)
            ) + cells.mark_text(color="#171b3a", fontSize=14).encode(text=alt.Text("margin", format=".2f")),
            height=330,
        )
        st.caption("Red loses money, blue makes money.")


def open_card(level, value):
    st.session_state[f"drill_{level}"] = value


with drill_tab:
    period = st.radio("Orders to look into", list(PERIODS), format_func=PERIODS.get, horizontal=True, key="drill_period")
    con.execute("create table drilled as select * from picked where period = ?", [period])
    # Each pick keeps only its own orders and opens the next level. The first level left open is the one shown.
    for place, level in zip(st.columns(3), LEVELS):
        values = [value for (value,) in con.execute(f"select distinct {level} from drilled order by 1").fetchall()]
        picked = place.selectbox(f"Drill into {LEVELS[level].lower()}", values, index=None, placeholder="All", key=f"drill_{level}")
        if picked is None:
            break
        con.execute(f"delete from drilled where {level} <> ?", [picked])
    if not values:
        nothing_to_show(period, "drill")
    elif picked is None:
        groups = measures(level, "drilled")
        st.caption(f"Margin per order for each {LEVELS[level].lower()}. Click a card to look inside it.")
        by_night_hour = period == "night" and level == "hour"
        if by_night_hour:
            st.caption("All orders of a store on one night share its cost equally, so compare hours by the margin before store cost.")
        with st.container(key="drill_cards", horizontal=True):
            for _, row in groups.iterrows():
                with st.container(key=f"open_{row[level]}"):
                    before = f"<br>Rs {row.margin_before_store:.2f} before store cost" if by_night_hour else ""
                    st.html(figure(row[level], f"Rs {row.margin:.2f}", f"{row.orders:,.0f} orders{before}", "loss" if row.margin < 0 else "profit"))
                    st.button(f"Open {row[level]}", key=f"card_{row[level]}", on_click=open_card, args=[level, row[level]])
        with st.expander(f"All six metrics by {LEVELS[level].lower()} as a table"):
            show(groups, f"{period}_by_{level}")
    else:
        show(
            con.execute(
                """
                select order_id, created_ist, customer_id, gmv, discount, delivery_fee,
                    round(margin_before_store, 2) as margin_before_store, round(store_cost, 2) as store_cost, round(margin, 2) as margin, on_time
                from drilled order by created_ist
                """
            ).df(),
            f"{period}_orders",
        )

with experiment_tab:
    st.caption("Free night delivery against a Rs 25 fee, over all 42,000 assigned users and all 8 weeks. The filters above do not apply here.")
    experiment = con.execute(f"select * from '{DATA / 'experiment.csv'}' order by line").df().set_index("metric")
    lift, cost = experiment.lift_pct["night orders per user"], experiment.lift_pct["night margin per user before store cost"]
    brought = figure("Free delivery brought", f"{lift:.2f}%", "more night orders per user")
    cut = figure("but cut the night margin per user by", f"{-cost:.2f}%", "before store cost")
    st.html(f'<div class="figures">{brought}{cut}</div>')
    weeks = experiment.filter(like="per user, week ", axis=0).assign(week=range(1, 9))
    base = alt.Chart(weeks).encode(
        x=alt.X("week:O", title="Week since launch", axis=alt.Axis(labelAngle=0)),
        tooltip=[
            alt.Tooltip("week", title="Week"),
            alt.Tooltip("difference", title="Extra orders per user"),
            alt.Tooltip("ci_low", title="95% interval, low"),
            alt.Tooltip("ci_high", title="95% interval, high"),
        ],
    )
    with st.container(key="panel_experiment"):
        st.subheader("Extra night orders per user, by week")
        st.altair_chart(
            base.mark_rule(strokeWidth=2.5, color=COLOURS["night"]).encode(y=alt.Y("ci_low", title=None), y2="ci_high")
            + base.mark_point(size=110, filled=True, opacity=1, color=COLOURS["night"]).encode(y="difference")
            + alt.Chart().mark_rule(strokeDash=[6, 4], strokeWidth=1.5, color="#5c6286").encode(y=alt.datum(0))
        )
        st.caption("Free delivery minus control, with 95% intervals. An interval that reaches the dashed zero line means the extra orders could be chance.")
    st.caption("In the tables below, a p-value of 0 means less than 0.0001.")
    for section, title in [("effect", "What free delivery changed"), ("randomisation", "Was the split fair? Group sizes, users before launch, and the night fee paid")]:
        with st.expander(title):
            show(experiment[experiment.section == section].reset_index().drop(columns=["line", "section"]), f"experiment_{section}")
