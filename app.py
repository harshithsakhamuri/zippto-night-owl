"""Zippto Night Owl dashboard: streamlit run app.py"""
from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

import ask
import metrics

ROOT = Path(__file__).parent
DATA = ROOT / "data/clean"
ORDERS = DATA / "dashboard.parquet"
REPORTS = "https://github.com/harshithsakhamuri/zippto-night-owl/blob/main/report"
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
# The colours of the charts. Those of everything else are in style.css and .streamlit/config.toml.
LIGHT = st.context.theme.type == "light"
if LIGHT:
    COLOURS = {"night": "#6d3fd9", "day": "#4f8a00"}
    INK, GREY, RED, CARD, FORECAST = "#1c1c1c", "#8a8a8a", "#d6404d", "#ffffff", "#b9a3ef"
    HEAT = ["#f2a3aa", "#ececec", "#a9d46a"]
else:
    COLOURS = {"night": "#a78bfa", "day": "#a9f23c"}
    INK, GREY, RED, CARD, FORECAST = "#f2f2f2", "#8d8d8d", "#ff8f8f", "#161616", "#5a4b8a"
    HEAT = ["#a63d4a", "#2e2e2e", "#4f7a14"]
GROUPS = {"control": "Control", "free_delivery": "Free delivery"}
OPEN_STORES = {"Bengaluru": 3, "Mumbai": 3, "Gurugram": 0, "Hyderabad": 0}  # the plan the What if tab starts with
SHARED_COST = "All orders of a store on one night share its cost equally"
QUESTIONS = ["Which city has the lowest margin?", "On-time at night vs day", "Night orders by week in Mumbai", "Repeat rate, free delivery vs control"]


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
    "margin_before_store": number("Margin per order before store cost, Rs"),
    "store_cost": number("Store cost per order, Rs"),
    "margin": number("Margin per order, Rs"),
    "repeat_rate": number("Repeat rate, %"),
    "on_time": number("On-time, %"),
    "arrived_on_time": "On time",
    "metric": "Metric",
    "free_delivery": st.column_config.NumberColumn("Free delivery"),
    "control": st.column_config.NumberColumn("Control"),
    "difference": st.column_config.NumberColumn("Difference"),
    "ci_low": st.column_config.NumberColumn("95% interval, low"),
    "ci_high": st.column_config.NumberColumn("95% interval, high"),
    "lift_pct": number("Lift, %"),
    "p_value": number("p-value", 4),
    "smallest_lift_pct": number("Smallest lift it would notice, %"),
    "total_before_store": number("Margin of all orders before store cost, Rs", 0),
    "result": number("Result, Rs", 0),
    "result_after_refunds": number("Result after refunds, Rs", 0),
    "orders_per_store_night": number("Orders per store and night", 1),
    "break_even": number("Needed to break even", 1),
    "starts": "Week starting",
    "kind": "Kind",
    "low": number("Low", 0),
    "high": number("High", 0),
    "issue": "Issue",
    "fix": "Fix",
    "rows_affected": number("Rows affected", 0),
    "rows_before": number("Rows before", 0),
    "rows_after": number("Rows after", 0),
    "proof": "Check",
    "rows_checked": number("Rows checked", 0),
    "rows_passed": number("Rows that pass", 0),
    "mistake": "Mistake",
    "delivered_orders": number("Delivered orders", 0),
    "night_orders_before_launch": number("Night orders before the launch", 0),
    "night_orders": number("Night orders", 0),
    "night_share_pct": number("Night share, %"),
    "night_margin": number("Margin per night order, Rs"),
}

st.set_page_config("Zippto Night Owl", page_icon=":owl:", layout="wide")
st.html(ROOT / "style.css")
with st.container(key="top", horizontal=True, vertical_alignment="center"):
    st.title("Do midnight-to-4 AM orders make or lose money?")
    other = "Dark" if LIGHT else "Light"
    st.html(f'<button class="theme" data-theme="{other}">{other} theme</button><script>{(ROOT / "theme.js").read_text()}</script>', width="content", unsafe_allow_javascript=True)
st.caption("Delivered orders from 28 September to 22 November 2026, the 8 weeks since night delivery launched. Times are IST.")
with st.container(horizontal=True):
    st.link_button("Read the report", f"{REPORTS}/report.pdf", icon=":material/description:")
    st.link_button("One-page CFO memo", f"{REPORTS}/cfo_memo.pdf", icon=":material/mail:")

con = duckdb.connect()
con.execute(f"create view orders as select *, strftime(created_ist, '%H:00') as hour from '{ORDERS}'")


def show(table, name):
    st.dataframe(table, hide_index=True, column_config=COLUMNS, placeholder="")
    st.download_button("Download as CSV", table.to_csv(index=False), f"zippto_{name}.csv", key=f"download_{name}", icon=":material/download:", on_click="ignore")


def period_colour(table):
    """Night and day in their fixed colours, with a legend for the ones in the table."""
    return alt.Color(
        "period",
        scale=alt.Scale(domain=list(COLOURS), range=list(COLOURS.values())),
        legend=alt.Legend(title=None, orient="top", values=table.period.unique().tolist(), labelExpr="datum.label == 'night' ? 'Night' : 'Day'"),
    )


def figure(above, number, below, style=""):
    return f'<div class="figure {style}">{above}<strong>{number}</strong>{below}</div>'


def show_figures(figures):
    st.html(f'<div class="figures">{"".join(figures)}</div>')


def all_or_some(column):
    """The last chip clicked decides: All clears the others, and any other chip clears All."""
    picked = st.session_state[column]
    if not picked or picked[-1] == "All":
        st.session_state[column] = ["All"]
    else:
        st.session_state[column] = [value for value in picked if value != "All"]


def pick(label, column, **options):
    """Show a filter and return the values to include."""
    everything = [value for (value,) in con.execute(f"select distinct {column} from orders order by 1").fetchall()]
    st.session_state.setdefault(column, ["All"])
    picked = st.pills(label, ["All", *everything], selection_mode="multi", key=column, wrap=True, on_change=all_or_some, args=[column], **options)
    return everything if picked == ["All"] else picked


def reset_filters():
    st.session_state.update(city=["All"], hour_band=["All"], experiment_group=["All"], weeks=(1, 8))


def nothing_to_show(period, place):
    with st.container(key=f"panel_empty_{place}", horizontal_alignment="center"):
        st.markdown(f"**No {period} orders in this selection.**")
        st.caption("The filters at the top leave none.")
        st.button("Reset filters", key=f"reset_{place}", on_click=reset_filters)


st.session_state.setdefault("weeks", (1, 8))
with st.container(key="filters"):
    left, right = st.columns([3, 2], gap="large")
    with left:
        cities = pick("City", "city")
        hour_bands = pick("Hour band", "hour_band")
    with right:
        groups = pick("Experiment group", "experiment_group", format_func=({"All": "All"} | GROUPS).get)
        first_week, last_week = st.slider("Weeks since launch", 1, 8, key="weeks")
        st.button("Reset filters", key="reset", icon=":material/restart_alt:", on_click=reset_filters)

# Everything below reads this table, so every figure on the page follows the filters.
con.execute(metrics.PICKED, {"cities": cities, "hour_bands": hour_bands, "groups": groups, "first_week": first_week, "last_week": last_week})
periods = con.execute(metrics.measures_sql("period", "picked")).df().set_index("period")
fast = con.execute("select period, 100 * avg(within_10_minutes::int) from picked group by period").df().set_index("period").squeeze(axis=1)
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


def plan(fee, stores, moved, saved=1):
    """The 8 weeks of each city with that fee and number of open stores, if that share of the closed stores' orders moves
    and that share of their cost is saved."""
    con.execute("create or replace table choice (city varchar, stores_open int)")
    con.executemany("insert into choice values (?, ?)", list(stores.items()))
    return con.execute(
        f"""
        with plans as (from '{DATA / 'store_plans.csv'}' where fee = $fee)
        select
            city,
            round(orders_stay + $moved * orders_move) as orders,
            margin_stay + $moved * margin_move as total_before_store,
            all_stores - coalesce(store_cost, 0) as closed_cost,
            coalesce(total_before_store - store_cost, 0) - (1 - $saved) * closed_cost as result,
            result - coalesce(refund_loss_stay + $moved * refund_loss_move, 0) as result_after_refunds,
            round(orders / store_nights, 1) as orders_per_store_night,
            round(store_cost / store_nights / ((total_before_store - refund_loss_stay - $moved * refund_loss_move) / orders), 1) as break_even,
            coalesce(variance_stay + $moved * $moved * variance_move + 2 * $moved * covariance, 0) as variance
        from choice
        left join plans using (city, stores_open)
        cross join (select max(store_cost) as all_stores from plans)
        order by city
        """,
        {"fee": fee, "moved": moved, "saved": saved},
    ).df()


def result_figure(above, cities):
    """The total of a plan, and how far off it could be: 1.96 standard errors either way. What really happened has no interval."""
    amount, after_refunds, margin_of_error = cities.result.sum(), cities.result_after_refunds.sum(), 1.96 * cities.variance.sum() ** 0.5
    below = f"over 8 weeks. After refunds Rs {after_refunds:,.0f}"
    if margin_of_error:
        below += f", 95% interval {after_refunds - margin_of_error:,.0f} to {after_refunds + margin_of_error:,.0f}"
    return figure(above, f"Rs {amount:,.0f}", below, "loss" if amount < 0 else "profit" if amount > 0 else "")


overview_tab, week_tab, margin_tab, drill_tab, experiment_tab, plan_tab, forecast_tab, answers_tab, ask_tab = st.tabs(
    ["Overview", "By week", "Margin build-up", "Drill-down", "Experiment", "What if", "Forecast", "Answers", "Ask"]
)


def name_lines(rows):
    return "".join(f'<div class="line"><span>{name}</span><b>{number}</b></div>' for name, number in rows)


experiment = con.execute(f"select * from '{DATA / 'experiment.csv'}' order by line").df().set_index("metric")
closing_risk = pd.read_csv(DATA / "closing_risk.csv", index_col="moved_pct")
# Per user and before store cost, times the users who had free delivery. A minus turns the lost margin into a cost.
waiver_cost = -experiment.loc["night margin per user before store cost", ["difference", "ci_low", "ci_high"]] * experiment.free_delivery["users"]


def show_overview():
    by_hour, margins, fix = st.columns([2, 1, 1])
    with by_hour.container(key="panel_hours", height="stretch"):
        st.subheader("Orders by hour")
        hours = con.execute("select hour, period, count(*) as orders from picked group by all order by period desc").df()
        st.altair_chart(
            alt.Chart(hours).mark_bar(cornerRadius=4).encode(
                x=alt.X("hour", title=None, axis=alt.Axis(labelAngle=0, labelOverlap=True), scale=alt.Scale(domain=[f"{hour:02}:00" for hour in range(24)])),
                y=alt.Y("orders", title=None, axis=alt.Axis(tickCount=4)),
                color=period_colour(hours),
                tooltip=[alt.Tooltip("hour", title="Hour"), alt.Tooltip("orders", title="Orders", format=",")],
            ),
            height=375,
        )
    both = "".join(
        figure(PERIODS[period], f'Rs <b data-value="{row.margin:.2f}">{row.margin:.2f}</b>', f"margin per order, {row.orders:,.0f} orders", period)
        for period, row in periods.sort_index(ascending=False).iterrows()
    )
    free = figure("Free night delivery cost", f"Rs {waiver_cost.difference:,.0f}", "over 8 weeks, measured in the experiment. Not filtered.")
    margins.html(f'<div class="margins">{both}{free}</div><script>{(ROOT / "count_up.js").read_text()}</script>', unsafe_allow_javascript=True)
    as_it_ran, planned = plan("Free for half the users", dict.fromkeys(OPEN_STORES, 4), 0), plan("Rs 25 for all", OPEN_STORES, 0.5)
    facts = name_lines([
        ("Night delivery fee", "Rs 25 for all"),
        ("Night stores", ", ".join(f"{stores} in {city}" for city, stores in OPEN_STORES.items() if stores)),
        ("If no order moves", "about break-even"),
        ("Closed-store cost that must stop", f"{closing_risk.saved_to_break_even_pct[50]:.0f}%"),
        ("As it ran", f"Rs {as_it_ran.result_after_refunds.sum():,.0f}"),
    ])
    below = "over 8 weeks after refunds, if half the orders of closed stores move to an open one. Untested, and not filtered: see What if."
    fix.html(figure("What could fix it", f"Rs {planned.result_after_refunds.sum():,.0f}", below + facts, "fix"))


def show_night_costs():
    """Where the money of a night order goes, and which cities lose it."""
    costs, cities = st.columns(2)
    night = con.execute("select avg(net_revenue), avg(rider_cost), avg(packaging), avg(store_cost) from picked where period = 'night'").fetchone()
    parts = list(zip(["Rider", "Packaging", "Night store"], night[1:], [INK, GREY, RED]))
    bar = "".join(f'<i style="flex: {cost}; background: {colour}"></i>' for _, cost, colour in parts)
    names = name_lines((f'<i class="dot" style="background: {colour}"></i>{name}', f"Rs {cost:.2f}") for name, cost, colour in parts)
    costs.html(figure("A night order earns", f"Rs {night[0]:.2f}", f'and costs Rs {sum(night[1:]):.2f}<div class="costs">{bar}</div>{names}'))
    by_city = con.execute("select city, count(*), avg(margin) from picked where period = 'night' group by city order by avg(margin) desc").fetchall()
    cities.html(figure("Night margin per order by city", "", name_lines((f"{city}, {orders:,} orders", f"Rs {margin:.2f}") for city, orders, margin in by_city)))


with overview_tab, st.container(key="overview"):
    show_overview()
    for period, heading in PERIODS.items():
        st.subheader(heading)
        if period not in periods.index:
            nothing_to_show(period, f"tiles_{period}")
            continue
        row, change, trend = periods.loc[period], changes.loc[period], weekly[weekly.period == period]
        with st.container(key=f"tiles_{period}", horizontal=True):
            for label, column, value, unit, note in [
                ("Orders", "orders", f"{row.orders:,.0f}", "%", None),
                ("GMV", "gmv", f"Rs {row.gmv / 1e6:.2f}M", "%", "Order value before discounts and refunds."),
                ("Average order value", "order_value", f"Rs {row.order_value:.2f}", "%", None),
                ("Margin per order", "margin", f"Rs {row.margin:.2f}", " Rs", "After rider, packaging and night store cost."),
                ("Repeat rate", None, f"{row.repeat_rate:.2f}%", None, f"Customers with a {period} order in this selection who placed 2 or more. It has no weekly line, because repeat orders build up over all the weeks."),
                ("On-time", "on_time", f"{row.on_time:.2f}%", " pts", f"Promised within 15 minutes at night and 10 by day. Within 10 minutes: {fast[period]:.2f}% of these {period} orders."),
            ]:
                extras = {}
                if len(trend) > 1 and column is None:
                    extras = {"delta": "all weeks together", "delta_color": "off", "delta_arrow": "off"}
                elif len(trend) > 1:
                    extras = {
                        "delta": f"{change[column]:+.2f}{unit}",
                        "delta_color": {"night": "violet", "day": "green"}[period],  # the period, not good or bad: most changes are small
                        "delta_description": f"wk {change.first_week:.0f}-{change.last_week:.0f}",
                        "chart_data": trend[column],
                        "chart_type": "area",
                    }
                st.metric(label, value, help=note, height="stretch", border=True, **extras)
    if "night" in periods.index:
        show_night_costs()

with week_tab:
    with st.container(key="panel_week"):
        column = st.segmented_control("Metric to show", list(TRENDS), format_func=TRENDS.get, default="margin", required=True, key="trend")
        week_axis = alt.X("week:O", title="Week since launch", axis=alt.Axis(labelAngle=0))
        lines = alt.Chart(weekly).mark_line(point={"size": 70}, strokeWidth=2.5).encode(
            x=week_axis,
            y=alt.Y(column, title=None),
            color=period_colour(weekly),
        )
        # An invisible block over each week, so that pointing anywhere near a week shows its night and day value.
        both = weekly.pivot(index="week", columns="period", values=column).reset_index()
        blocks = alt.Chart(both).mark_rect(opacity=0).encode(
            x=week_axis,
            tooltip=[alt.Tooltip("week", title="Week")] + [alt.Tooltip(period, title=period.capitalize(), format=",") for period in both.columns[1:]],
        )
        zero = alt.Chart().mark_rule(color=INK).encode(y=alt.datum(0))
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
                    color=alt.condition(alt.FieldOneOfPredicate("step", ["Net revenue", "Margin"]), alt.value(COLOURS[row.period]), alt.value(GREY)),
                )
                + chart.mark_text(align="left", dx=6, fontSize=13, color=INK).encode(x="label_at", text=alt.Text("amount", format="+.2f")),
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
            cells.mark_rect(stroke=CARD, strokeWidth=3).encode(
                color=alt.Color("margin", scale=alt.Scale(domain=[-100, 0, 100], range=HEAT, clamp=True), legend=None)
            ) + cells.mark_text(color=INK, fontSize=14).encode(text=alt.Text("margin", format=".2f")),
            height=330,
        )
        st.caption("Red loses money, green makes money. No orders were placed between 04:00 and 06:00.")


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
        groups = con.execute(metrics.measures_sql(level, "drilled")).df()
        st.caption(f"Margin per order for each {LEVELS[level].lower()}. Click a card to look inside it.")
        by_night_hour = period == "night" and level == "hour"
        if by_night_hour:
            st.caption(f"{SHARED_COST}, so compare hours by the margin before store cost.")
        with st.container(key="drill_cards", horizontal=True):
            for _, row in groups.iterrows():
                with st.container(key=f"open_{row[level]}"):
                    before = f"<br>Rs {row.margin_before_store:.2f} before store cost" if by_night_hour else ""
                    st.html(figure(row[level], f"Rs {row.margin:.2f}", f"{row.orders:,.0f} orders{before}", "loss" if row.margin < 0 else "profit"))
                    st.button(f"Open {row[level]}", key=f"card_{row[level]}", on_click=open_card, args=[level, row[level]])
        with st.expander(f"All six metrics by {LEVELS[level].lower()} as a table"):
            show(groups.drop(columns="total_margin"), f"{period}_by_{level}")
    else:
        show(
            con.execute(
                """
                select order_id, created_ist, customer_id, gmv, discount, delivery_fee,
                    round(margin_before_store, 2) as margin_before_store, round(store_cost, 2) as store_cost, round(margin, 2) as margin, on_time as arrived_on_time
                from drilled order by created_ist
                """
            ).df(),
            f"{period}_orders",
        )

with experiment_tab:
    st.caption("Free night delivery against a Rs 25 fee, over all 42,000 assigned users and all 8 weeks. The filters above do not apply here.")
    lift, cost = experiment.lift_pct["night orders per user"], experiment.lift_pct["night margin per user before store cost"]
    brought = figure("Free delivery brought", f"{lift:.2f}%", "more night orders per user")
    cut = figure("but cut the night margin per user by", f"{-cost:.2f}%", "before store cost")
    show_figures([brought, cut, figure("In all, free delivery cost about", f"Rs {waiver_cost.difference:,.0f}", f"of night margin in 8 weeks, 95% interval {waiver_cost.ci_high:,.0f} to {waiver_cost.ci_low:,.0f}")])
    waiver = pd.read_csv(DATA / "waiver_cost.csv").all_users
    st.markdown(f"**Why it lost money:** it gave up Rs {-waiver[0]:,} in delivery fees to earn Rs {waiver[1]:,} on the extra orders.")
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
            + alt.Chart().mark_rule(strokeDash=[6, 4], strokeWidth=1.5, color=INK).encode(y=alt.datum(0))
        )
        st.caption("Free delivery minus control, with 95% intervals. An interval that reaches the dashed zero line means the extra orders could be chance.")
        early, late = experiment.lift_pct["night orders per user, weeks 1-2"], experiment.lift_pct["night orders per user, weeks 7-8"]
        st.markdown(f"**The lift did not last:** {early:.2f}% in weeks 1 and 2, {late:.2f}% in weeks 7 and 8, which could be chance.")
    st.caption("In the tables below, a p-value of 0 means less than 0.0001. There is no lift where the control group is below zero.")
    experiment["lift_pct"] = experiment.lift_pct.where(experiment.control > 0)
    verdicts = {
        "effect": "Free delivery brought more orders per night customer. There is no clear sign of more customers: the share of users who ordered at night (conversion) and the order value moved no more than chance allows.",
        "randomisation": "Fair enough. The group sizes fit a coin flip. Two rows differ more than chance usually gives, users who had ordered before launch and days since signup, "
        f"but both gaps are small. With the same mix of users on these two, the lift would be {experiment.lift_pct['night orders per user, same mix of users']:.2f}% instead of {lift:.2f}%.",
    }
    for section, title in [("effect", "What free delivery changed"), ("randomisation", "Was the split fair? Group sizes, users before launch, and the night fee paid")]:
        with st.expander(title):
            st.markdown(verdicts[section])
            show(experiment[experiment.section == section].reset_index().drop(columns=["line", "section"]), f"experiment_{section}")


# The last tabs do not use the filters. As fragments, a click inside one reruns only that tab, not the whole page.
@st.fragment
def show_plan():
    st.caption("The same 8 weeks of nights, replayed with another fee and fewer night stores. The filters above do not apply here.")
    with st.container(key="panel_plan"):
        left, right = st.columns(2, gap="large")
        fee = left.segmented_control("Night delivery fee", ["Free for half the users", "Rs 25 for all"], default="Rs 25 for all", required=True, key="plan_fee")
        moved = right.slider("Orders of a closed store that move to an open one in the same city", 0, 100, 50, step=10, format="%d%%", key="plan_moved") / 100
        saved = left.slider("Cost of a closed store, Rs 2,300 a night, that really stops", 0, 100, 100, step=10, format="%d%%", key="plan_saved") / 100
        same_store = con.execute(f"select same_store_pct from '{DATA / 'store_choice.csv'}'").fetchone()[0]
        right.caption(f"Night customers are not tied to a store: {same_store}% of their next night orders went to the same one, as chance gives with four stores in a city.")
        with st.container(horizontal=True, gap="large"):
            stores = {
                city: st.segmented_control(f"Night stores in {city}", range(5), default=open_stores, required=True, key=f"plan_{city}", width="content")
                for city, open_stores in OPEN_STORES.items()
            }
    as_it_ran, planned = plan("Free for half the users", dict.fromkeys(stores, 4), 0), plan(fee, stores, moved, saved)
    show_figures([
        result_figure("Nights as they ran, 16 stores", as_it_ran.assign(variance=0)),
        result_figure("Nights with this plan", planned),
        result_figure("This plan if no order moves", plan(fee, stores, 0, saved)),
    ])
    closed_cost = planned.closed_cost.sum()
    if closed_cost:
        # What the plan would make if the whole cost stopped, as a share of that cost: this much of it may stay.
        may_stay = planned.result_after_refunds.sum() / closed_cost + 1 - saved
        if 0 <= may_stay <= 1:
            st.caption(f"After refunds, this plan breaks even if at least {100 * (1 - may_stay):.0f}% of the cost of the closed stores really stops.")
    left, right = st.columns(2)
    with left.container(key="panel_plan_result", height="stretch"):
        st.subheader("Result by city after refunds, Rs")
        both = pd.concat([as_it_ran.assign(plan="As they ran"), planned.assign(plan="This plan")])
        st.altair_chart(
            alt.Chart(both).mark_bar(cornerRadius=4).encode(
                x=alt.X("result_after_refunds", title=None, axis=alt.Axis(format="~s", tickCount=5)),
                y=alt.Y("city", title=None),
                yOffset="plan",
                color=alt.Color("plan", scale=alt.Scale(range=[GREY, COLOURS["night"]]), legend=alt.Legend(title=None, orient="top")),
                tooltip=[alt.Tooltip("city", title="City"), alt.Tooltip("plan", title="Nights"), alt.Tooltip("result_after_refunds", title="Result after refunds, Rs", format=",.0f")],
            ),
            height=320,
        )
    with right.container(key="panel_plan_break_even", height="stretch"):
        st.subheader("Orders per open store and night")
        if not any(stores.values()):
            st.markdown("**No night store is open in this plan.**")
        bars = alt.Chart(planned.dropna()).encode(
            y=alt.Y("city", title=None),
            tooltip=[alt.Tooltip("city", title="City"), alt.Tooltip("orders_per_store_night", title="Orders", format=".1f"), alt.Tooltip("break_even", title="Needed to break even", format=".1f")],
        )
        st.altair_chart(
            bars.mark_bar(size=24, cornerRadius=4, color=COLOURS["night"]).encode(x=alt.X("orders_per_store_night", title=None, axis=alt.Axis(tickCount=6)))
            + bars.mark_tick(size=44, thickness=3, color=INK).encode(x="break_even"),
            height=250,
        )
        busiest = con.execute("select max(orders) from (select count(*) as orders from orders where period = 'night' group by store_id, created_ist::date)").fetchone()[0]
        st.caption(f"The thin line is what a store needs to cover its cost of a night after refunds. The most orders any store has handled in one night is {busiest}.")
    st.caption(
        "The stores with the fewest night orders close first. Orders that do not move are lost. "
        "Rs 25 for all assumes that every user would order like the control group, which paid it. Zippto carries only 22% of refunds and discounts, as in the cost sheet. The intervals cover chance only, not these assumptions."
    )
    with st.expander("This plan as a table"):
        show(planned.drop(columns=["variance", "closed_cost"]).round(2), "plan")


@st.fragment
def show_forecast():
    with st.container(key="panel_forecast"):
        st.subheader("Night orders a week, with the next 4 weeks")
        place = st.segmented_control("City to forecast", ["all", *OPEN_STORES], format_func=lambda city: city.capitalize(), default="all", required=True, key="forecast_city")
        weeks = con.execute(f"select *, strftime(week_starting, '%-d %b') as starts from '{DATA / 'forecast.csv'}' where city = ? order by week_starting", [place]).df()
        coming = weeks[weeks.kind == "forecast"]
        bars = alt.Chart(weeks).encode(
            x=alt.X("starts", sort=None, title="Week starting", axis=alt.Axis(labelAngle=0)),
            tooltip=[alt.Tooltip("starts", title="Week starting"), alt.Tooltip("orders", title="Orders", format=","), alt.Tooltip("low", title="Low", format=","), alt.Tooltip("high", title="High", format=",")],
        )
        st.altair_chart(
            bars.mark_bar(cornerRadius=4, width=alt.RelativeBandSize(0.6)).encode(
                y=alt.Y("orders", title=None),
                color=alt.Color("kind", scale=alt.Scale(range=[COLOURS["night"], FORECAST]), legend=alt.Legend(title=None, orient="top", labelExpr="datum.label == 'actual' ? 'Actual' : 'Forecast'")),
            )
            + bars.mark_rule(strokeWidth=2, color=INK).encode(y="low", y2="high"),
            height=320,
        )
        st.caption(
            f"About {coming.orders.iloc[0]:,.0f} orders a week, {coming.orders.sum():,.0f} in all, if stores and fees stay as they are. "
            "The forecast is the average of weeks 5 to 8. The thin lines show the largest miss when weeks 1 to 4 forecast weeks 5 to 8 the same way."
        )
    with st.expander("The weeks as a table"):
        show(weeks[["starts", "kind", "orders", "low", "high"]], "forecast")
    with st.container(key="panel_habit"):
        st.subheader("Do night customers order more during the day too?")
        day_orders = pd.read_csv(DATA / "day_orders.csv")
        show_figures(figure(row.customers.capitalize(), f"{row.day_orders_since:.2f}", f"day orders each since launch, {row.day_orders_before:.2f} before") for row in day_orders.itertuples())
        st.caption("No. They place as many day orders as everyone else, and as many as before night delivery started.")
    with st.container(key="panel_repeat"):
        st.subheader("Do night customers come back out of habit?")
        rates = pd.read_csv(DATA / "repeat_rate.csv", index_col="experiment_group").loc["all"]
        show_figures([
            figure("Ordered 2 or more times", f"{rates.repeat_rate:.2f}%", "of night customers"),
            figure("Expected by chance", f"{rates.by_chance:.2f}%", f"if their {rates.orders_each:.2f} orders each came at random"),
        ])
        st.caption("There is no sign of it. The repeat rate is high because 8 weeks is a long time, not because one night order leads to the next.")


def show_answers():
    st.caption("The 12 questions of the challenge. Open one to see its query. The filters above do not apply here.")
    for row in pd.read_csv(DATA / "answers.csv").itertuples():
        with st.expander(f"{row.question} **{row.answer.replace('_', ' ')}**"):
            st.code(row.query, language="sql")
    st.subheader("Data quality")
    for name, title in [("data_quality", "How the data was cleaned"), ("cleaning_checks", "Are the fixes right?"), ("cleaning_mistakes", "What each mistake would have done")]:
        with st.expander(title):
            show(pd.read_csv(DATA / f"{name}.csv").drop(columns="line", errors="ignore"), name)


def ask_example(example):
    st.session_state.question = example


def remember_last():
    """A follow-up builds on the last question that was understood."""
    st.session_state.previous = st.session_state.answer


def plain(value):
    return GROUPS.get(value, f"Week {value}" if isinstance(value, int) else value)


@st.fragment
def show_answer():
    st.subheader("Ask about the orders")
    st.session_state.setdefault("question", QUESTIONS[0])
    question = st.text_input("Your question", key="question", on_change=remember_last)
    with st.container(horizontal=True):
        for example in QUESTIONS:
            st.button(example, key=f"ask_{example}", on_click=ask_example, args=[example])
    st.caption("Then ask a follow-up, such as “what about Mumbai?”, “by week” or “only week 8”.")
    answer = ask.read(question, st.session_state.get("previous"))
    if answer is None:
        st.markdown("**This box cannot answer that.**")
        st.caption(
            "It turns a question down when it does not know one of the words. It knows orders, GMV, average order value, margin per order (also before store cost), total margin, repeat rate and on-time %. "
            "Add night or day, a city, a store such as SHYD00, weeks or an experiment group, or split by one of them, as in “margin by store in Mumbai”."
        )
    else:
        st.session_state.answer = answer
        metric, split, wanted = answer
        label, style, _ = ask.METRICS[metric]
        split_name = split.replace("_id", "").replace("_", " ") if split else "night and day"
        only = ", ".join(str(plain(value)) for values in wanted.values() for value in values) or "all orders"
        st.caption(f"Read as: {label} by {split_name}, for {only}. The filters above do not apply here.")
        condition = " and ".join(f"{column} in {values}" for column, values in wanted.items()) or "true"
        sql = metrics.measures_sql(f"{split}, period" if split else "period", "orders", condition)
        found = con.execute(sql).df().sort_values("period", ascending=False, kind="stable")
        found["shown"] = found[metric].map(style.format)
        if found.empty:
            st.markdown("**No orders match that question.**")
        elif split is None:
            show_figures(figure(row.period.capitalize(), row.shown, label.lower()) for row in found.itertuples())
        else:
            found["part"] = found[split].map(plain)
            for period, rows in found.groupby("period", sort=False):
                low, high = rows.loc[rows[metric].idxmin()], rows.loc[rows[metric].idxmax()]
                st.markdown(f"**{period.capitalize()}:** lowest {low.part} ({low.shown}), highest {high.part} ({high.shown}).")
            if metric in ("margin", "total_margin") and split in ("hour", "hour_band", "experiment_group") and "night" in set(found.period):
                st.caption(f"{SHARED_COST}, so compare night orders by asking for the margin before store cost.")
            # The numbers stand right of the bars, or right of zero for a loss, so the scale leaves room there.
            found["label_at"] = found[metric].clip(lower=0)
            left, right = min(0, found[metric].min()), found.label_at.max()
            # Night and day get a bar each where a part has both. An hour has only one of them.
            side_by_side = {"yOffset": alt.YOffset("period", sort=list(COLOURS))} if found.part.duplicated().any() else {}
            bars = alt.Chart(found).encode(
                y=alt.Y("part", title=None),
                tooltip=[alt.Tooltip("part", title=split_name.capitalize()), alt.Tooltip("period", title="Period"), alt.Tooltip("shown", title=label)],
                **side_by_side,
            )
            st.altair_chart(
                bars.mark_bar(cornerRadius=4).encode(
                    x=alt.X(metric, title=None, axis=None, scale=alt.Scale(domain=[left, right + 0.4 * (right - left)], nice=False)), color=period_colour(found)
                )
                + bars.mark_text(align="left", dx=6, color=INK).encode(x="label_at", text="shown"),
                height=80 + 26 * len(found),
            )
        with st.expander("The SQL behind this answer"):
            st.code(sql, language="sql")


with plan_tab:
    show_plan()
with forecast_tab:
    show_forecast()
with answers_tab:
    show_answers()
with ask_tab, st.container(key="panel_ask"):
    show_answer()
