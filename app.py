"""Zippto Night Owl dashboard: streamlit run app.py"""
from pathlib import Path

import altair as alt
import duckdb
import streamlit as st

ORDERS = Path(__file__).parent / "data/clean/dashboard.parquet"
PERIODS = {"night": "Night, 00:00-04:00", "day": "Day, 04:00-24:00"}
COLOURS = alt.Scale(domain=["night", "day"], range=["#257de0", "#f47230"])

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
    select * from '{ORDERS}'
    where city in $cities and hour_band in $hour_bands and experiment_group in $groups
        and week between $first_week and $last_week
    """,
    {"cities": cities, "hour_bands": hour_bands, "groups": groups, "first_week": first_week, "last_week": last_week},
)

for period, heading in PERIODS.items():
    st.subheader(heading)
    orders, gmv, order_value, margin, on_time = con.execute(
        "select count(*), sum(gmv), avg(gmv), avg(margin), 100 * avg(on_time::int) from picked where period = ?", [period]
    ).fetchone()
    if not orders:
        st.info(f"No {period} orders in this selection.")
        continue
    (repeat_rate,) = con.execute(
        """
        select 100 * avg((orders >= 2)::int)
        from (select count(*) as orders from picked where period = ? group by customer_id)
        """,
        [period],
    ).fetchone()
    tiles = st.columns(6)
    tiles[0].metric("Orders", f"{orders:,}")
    tiles[1].metric("GMV", f"Rs {gmv / 1e6:.2f}M", help="Order value before discounts and refunds.")
    tiles[2].metric("Average order value", f"Rs {order_value:.2f}")
    tiles[3].metric("Margin per order", f"Rs {margin:.2f}", help="After rider, packaging and night store cost.")
    tiles[4].metric("Repeat rate", f"{repeat_rate:.2f}%", help=f"Customers with a {period} order in this selection who placed 2 or more.")
    tiles[5].metric("On-time", f"{on_time:.2f}%", help="Promised within 15 minutes at night and 10 by day.")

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
            color=alt.Color("period", scale=COLOURS, sort=["night", "day"], legend=alt.Legend(title=None, orient="top")),
            tooltip=["week", "period", alt.Tooltip(column, format=",")],
        ),
        width="stretch",
    )
with st.expander("The weekly figures as a table"):
    st.dataframe(weekly, hide_index=True)
