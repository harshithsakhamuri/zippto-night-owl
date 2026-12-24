"""Zippto Night Owl dashboard: streamlit run app.py"""
from pathlib import Path

import altair as alt
import duckdb
import streamlit as st

DATA = Path(__file__).parent / "data/clean"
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
COLOURS = {"night": "#257de0", "day": "#f47230"}

st.set_page_config("Zippto Night Owl", layout="wide")
st.title("Do midnight-to-4 AM orders make or lose money?")
st.caption("Delivered orders from 28 September to 22 November 2026, the 8 weeks since night delivery launched. Times are IST.")

con = duckdb.connect()


def choices(column):
    return [value for (value,) in con.execute(f"select distinct {column} from '{ORDERS}' order by 1").fetchall()]


def pick(place, label, column, **options):
    """Show a filter. Nothing picked means everything."""
    everything = choices(column)
    return place.multiselect(label, everything, key=column, placeholder="All", **options) or everything


places = st.columns(4)
cities = pick(places[0], "City", "city")
hour_bands = pick(places[1], "Hour band", "hour_band")
first_week, last_week = places[2].slider("Weeks since launch", 1, 8, (1, 8), key="weeks")
groups = pick(places[3], "Experiment group", "experiment_group", format_func={"control": "Control", "free_delivery": "Free delivery"}.get)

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
for period, heading in PERIODS.items():
    st.subheader(heading)
    if period not in periods.index:
        st.info(f"No {period} orders in this selection.")
        continue
    row = periods.loc[period]
    tiles = st.columns(6)
    tiles[0].metric("Orders", f"{row.orders:,.0f}")
    tiles[1].metric("GMV", f"Rs {row.gmv / 1e6:.2f}M", help="Order value before discounts and refunds.")
    tiles[2].metric("Average order value", f"Rs {row.order_value:.2f}")
    tiles[3].metric("Margin per order", f"Rs {row.margin:.2f}", help="After rider, packaging and night store cost.")
    tiles[4].metric("Repeat rate", f"{row.repeat_rate:.2f}%", help=f"Customers with a {period} order in this selection who placed 2 or more.")
    tiles[5].metric("On-time", f"{row.on_time:.2f}%", help="Promised within 15 minutes at night and 10 by day.")

week_tab, margin_tab, drill_tab, experiment_tab = st.tabs(["By week", "Margin build-up", "Drill-down", "Experiment"])

with week_tab:
    weekly = con.execute(
        """
        select week, period, count(*) as orders, round(avg(margin), 2) as margin
        from picked group by week, period order by week, period desc
        """
    ).df()
    places = st.columns(2)
    for place, column, title in [(places[0], "margin", "Margin per order by week, Rs"), (places[1], "orders", "Orders by week")]:
        place.subheader(title)
        place.altair_chart(
            alt.Chart(weekly).mark_line(point={"size": 70}, strokeWidth=2).encode(
                x=alt.X("week:O", title="Week since launch", axis=alt.Axis(labelAngle=0)),
                y=alt.Y(column, title=None),
                color=alt.Color("period", scale=alt.Scale(domain=list(COLOURS), range=list(COLOURS.values())), legend=alt.Legend(title=None, orient="top")),
                tooltip=["week", "period", alt.Tooltip(column, format=",")],
            ),
            width="stretch",
        )
    with st.expander("The weekly figures as a table"):
        st.dataframe(weekly, hide_index=True)

with margin_tab:
    places = st.columns(2)
    places[0].subheader("From GMV to margin, Rs per order")
    steps = con.execute(
        f"select period, round(avg(columns({list(STEPS)})), 2) from picked group by period order by period desc"
    ).df().set_index("period").T.rename(STEPS).reset_index(names="step")
    places[0].dataframe(
        steps,
        hide_index=True,
        column_config={
            "step": "Step",
            "night": st.column_config.NumberColumn("Night", format="%.2f"),
            "day": st.column_config.NumberColumn("Day", format="%.2f"),
        },
    )
    places[0].caption("Net revenue is 22% of (GMV - discount) plus the delivery fee.")
    places[1].subheader("Margin per order by hour band and city, Rs")
    bands = con.execute("select hour_band, city, round(avg(margin), 2) as margin from picked group by hour_band, city").df()
    cells = alt.Chart(bands).encode(
        x=alt.X("city", title=None, axis=alt.Axis(labelAngle=0, orient="top")),
        y=alt.Y("hour_band", title=None),
        tooltip=["hour_band", "city", "margin"],
    )
    places[1].altair_chart(
        cells.mark_rect(stroke="white", strokeWidth=2).encode(
            color=alt.Color("margin", scale=alt.Scale(domain=[-100, 0, 100], range=["#ec8a8a", "#efefef", "#84b9f3"], clamp=True), legend=None)
        ) + cells.mark_text(color="#191919", fontSize=14).encode(text=alt.Text("margin", format=".2f")),
        width="stretch",
        height=330,
    )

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
        st.info(f"No {period} orders in this selection.")
    elif picked is None:
        groups = measures(level, "drilled")
        bars = alt.Chart(groups).encode(
            x=alt.X("margin", title="Margin per order, Rs", axis=alt.Axis(tickCount=6)),
            y=alt.Y(level, title=None),
            tooltip=[level, alt.Tooltip("orders", format=","), "margin_before_store", "margin"],
        )
        st.altair_chart(bars.mark_bar(size=18, color=COLOURS[period]), width="stretch", height=70 + 32 * len(groups))
        st.dataframe(
            groups,
            hide_index=True,
            column_config={
                level: LEVELS[level],
                "orders": st.column_config.NumberColumn("Orders", format="localized"),
                "gmv": st.column_config.NumberColumn("GMV, Rs", format="localized"),
                "order_value": st.column_config.NumberColumn("Average order value, Rs", format="%.2f"),
                "margin_before_store": st.column_config.NumberColumn("Margin before store cost, Rs", format="%.2f"),
                "margin": st.column_config.NumberColumn("Margin, Rs", format="%.2f"),
                "repeat_rate": st.column_config.NumberColumn("Repeat rate, %", format="%.2f"),
                "on_time": st.column_config.NumberColumn("On-time, %", format="%.2f"),
            },
        )
        st.caption("All orders of a store on one night share its cost equally, so compare hours by the margin before store cost.")
    else:
        st.dataframe(
            con.execute(
                """
                select order_id, created_ist, customer_id, gmv, discount, delivery_fee,
                    round(margin_before_store, 2) as margin_before_store, round(store_cost, 2) as store_cost, round(margin, 2) as margin, on_time
                from drilled order by created_ist
                """
            ).df(),
            hide_index=True,
        )

with experiment_tab:
    st.caption("Free night delivery against a Rs 25 fee, over all 42,000 assigned users and all 8 weeks. The filters above do not apply here.")
    experiment = con.execute(f"select * from '{DATA / 'experiment.csv'}' order by line").df().set_index("metric")
    lift, cost = experiment.lift_pct["night orders per user"], experiment.lift_pct["night margin per user before store cost"]
    st.markdown(f"**Free delivery brought {lift:.2f}% more night orders, but cut the night margin per user before store cost by {-cost:.2f}%.**")
    st.subheader("Extra night orders per user, by week")
    weeks = experiment.filter(like="per user, week ", axis=0).assign(week=range(1, 9))
    base = alt.Chart(weeks).encode(
        x=alt.X("week:O", title="Week since launch", axis=alt.Axis(labelAngle=0)),
        tooltip=["week", "difference", "ci_low", "ci_high"],
    )
    st.altair_chart(
        base.mark_rule(strokeWidth=2, color=COLOURS["night"]).encode(y=alt.Y("ci_low", title=None), y2="ci_high")
        + base.mark_point(size=90, filled=True, opacity=1, color=COLOURS["night"]).encode(y="difference")
        + alt.Chart().mark_rule(strokeDash=[6, 4], strokeWidth=1.5, color="#666666").encode(y=alt.datum(0)),
        width="stretch",
    )
    st.caption("Free delivery minus control, with 95% intervals. An interval that reaches the dashed zero line means the extra orders could be chance.")
    st.caption("In the tables below, a p-value of 0 means less than 0.0001.")
    for section, title in [("effect", "What free delivery changed"), ("randomisation", "Was the split fair? Group sizes, users before launch, and the night fee paid")]:
        st.subheader(title)
        st.dataframe(
            experiment[experiment.section == section].reset_index().drop(columns=["line", "section"]),
            hide_index=True,
            column_config={
                "metric": "Metric",
                "free_delivery": "Free delivery",
                "control": "Control",
                "difference": "Difference",
                "ci_low": "95% interval, low",
                "ci_high": "95% interval, high",
                "lift_pct": "Lift, %",
                "p_value": "p-value",
            },
        )
