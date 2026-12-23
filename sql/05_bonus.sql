-- The two bonus questions.

-- 1. Do night customers order more during the day too? Every order before launch was a day order.
create table day_orders as
select
    if(night_orders > 0, 'night customers', 'other customers') as customers,
    count(*) as users,
    round(avg(orders_before), 4) as day_orders_before,
    round(avg(day_orders), 4) as day_orders_since,
    round(1.96 * stddev(day_orders) / sqrt(count(*)), 4) as margin_of_error
from assigned_users
group by customers;

-- 2. How many night orders will the next 4 weeks bring? First, the orders of each week so far.
create table night_weeks as
select week, coalesce(city, 'all') as city, count(*) as orders
from since_launch
where is_night
group by week, cube (city);

-- Orders have been level since week 4, so the forecast is the average of weeks 5 to 8. Its range comes from a test:
-- weeks 1 to 4 forecast weeks 5 to 8 in the same way, and the largest weekly miss sets the range.
create table forecast as
with tested as (
    select *, avg(orders) filter (where week <= 4) over (partition by city) as test_forecast
    from night_weeks
),
next_weeks as (
    select city, avg(orders) as orders, max(abs(orders / test_forecast - 1)) as miss
    from tested
    where week >= 5
    group by city
)
select date '2026-09-28' + 7 * (week - 1)::int as week_starting, city, 'actual' as kind, orders, null as low, null as high
from night_weeks
union all
select
    date '2026-09-28' + 7 * (w.week - 1)::int, city, 'forecast',
    round(orders)::int, round(orders * (1 - miss))::int, round(orders * (1 + miss))::int
from next_weeks
cross join range(9, 13) w(week);
