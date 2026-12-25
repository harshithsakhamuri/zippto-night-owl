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

-- Is the repeat rate a habit? If orders came at random, at one steady rate for all night customers, some would still order twice.
-- by_chance is that share for the same number of orders each (a Poisson distribution without its zeros).
create table repeat_rate as
with recursive night_customers as (
    select
        coalesce(experiment_group, 'all') as experiment_group,
        count(*) as night_customers,
        avg(night_orders) as orders_each,
        avg((night_orders >= 2)::int) as repeat_rate
    from assigned_users
    where night_orders > 0
    group by cube (experiment_group)
),
-- orders_each leaves out users with no night order, so the rate behind it is lower. 50 rounds of correcting it settle on that rate.
rates as (
    select experiment_group, orders_each, orders_each as rate, 1 as round
    from night_customers
    union all
    select experiment_group, orders_each, orders_each * (1 - exp(-rate)), round + 1
    from rates
    where round < 50
)
select
    experiment_group,
    night_customers,
    round(n.orders_each, 4) as orders_each,
    round(100 * repeat_rate, 2) as repeat_rate,
    round(100 * (1 - rate * exp(-rate) / (1 - exp(-rate))), 2) as by_chance
from night_customers n
join rates r using (experiment_group)
where r.round = 50;

-- Did nights take orders from the day? Day orders per store and day, in stores that open at night and in stores that do not,
-- over the 56 days before and since launch.
create table store_day_orders as
with per_store as (
    select
        night_enabled,
        count(*) filter (where created_ist < '2026-09-28') / 56 as before,
        count(*) filter (where created_ist >= '2026-09-28') / 56 as since
    from orders
    join raw_stores using (store_id)
    where not is_night
    group by store_id, night_enabled
),
changes as (
    select night_enabled, count(*) as number, avg(before) as before, avg(since) as since,
        avg(since - before) as change, var_samp(since - before) / count(*) as variance
    from per_store
    group by night_enabled
)
select
    if(night_enabled, 'open at night', 'closed at night') as stores,
    number,
    round(before, 2) as day_orders_before,
    round(since, 2) as day_orders_since,
    round(change, 2) as change,
    round(sum(if(night_enabled, change, -change)) over (), 2) as gap,
    -- 2.06 standard errors instead of 1.96, because there are only 28 stores.
    round(2.06 * sqrt(sum(variance) over ()), 2) as margin_of_error
from changes;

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
