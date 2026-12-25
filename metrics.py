"""The SQL behind the dashboard's figures. It is kept apart from the page so that the tests check the same queries."""

PICKED = """
create or replace temp table picked as
select * from orders
where city in $cities and hour_band in $hour_bands and experiment_group in $groups
    and week between $first_week and $last_week
"""


def measures_sql(column, table, condition="true"):
    """The six metrics, plus the margin before store cost and the total margin, for each value of a column."""
    return f"""select
    {column},
    count(*) as orders,
    round(sum(gmv), 2) as gmv,
    round(avg(gmv), 2) as order_value,
    round(avg(margin_before_store), 2) as margin_before_store,
    round(avg(margin), 2) as margin,
    round(sum(margin)) as total_margin,
    round(100 * count(distinct customer_id) filter (customer_orders >= 2) / count(distinct customer_id), 2) as repeat_rate,
    round(100 * avg(on_time::int), 2) as on_time
from (
    select *, count(*) over (partition by {column}, customer_id) as customer_orders
    from {table}
    where {condition}
)
group by {column}
order by {column}"""
