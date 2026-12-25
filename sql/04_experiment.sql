-- Compares the free-delivery group with the control group. Every assigned user counts, also those who never ordered.

-- One row per assigned user. A user without orders gets zeros and stays in, so the groups stay as they were drawn.
create table assigned_users as
select
    a.customer_id,
    a.experiment_group,
    c.city,
    c.signup_date::date as signup_date,
    count(*) filter (where o.created_ist < '2026-09-28') as orders_before,
    sum(if(o.created_ist < '2026-09-28', o.gmv, 0)) as gmv_before,
    count(*) filter (where s.is_night) as night_orders,
    count(*) filter (where s.is_night and s.week <= 2) as night_orders_weeks_1_2,
    count(*) filter (where s.is_night and s.week >= 7) as night_orders_weeks_7_8,
    sum(if(s.is_night, s.gmv, 0)) as night_gmv,
    sum(if(s.is_night, s.delivery_fee, 0)) as night_fees,
    sum(if(s.is_night, s.margin_before_store, 0)) as night_margin_before_store,
    sum(if(s.is_night and s.week <= 2, s.margin_before_store, 0)) as night_margin_weeks_1_2,
    sum(if(s.is_night and s.week >= 7, s.margin_before_store, 0)) as night_margin_weeks_7_8,
    sum(if(s.is_night, s.margin, 0)) as night_margin,
    count(*) filter (where s.is_night and s.delivered_minutes <= s.promised_minutes) as night_on_time,
    count(distinct s.week) filter (where s.is_night and s.week >= 7) as night_weeks_7_8,
    sum(if(not s.is_night, s.margin, 0)) as day_margin,
    count(*) filter (where not s.is_night) as day_orders
from raw_experiment_assignment a
join raw_customers c using (customer_id)
left join orders o using (customer_id)
left join since_launch s using (order_id)
group by all;

-- One row per user and metric. A metric is sum(top) / sum(bottom): per user when bottom is 1, per order when it counts orders.
create table metrics as
select experiment_group, m.*
from (
    select
        *,
        -- The groups differ a little in who had ordered before and in signup dates. This weight gives both the same mix.
        count(*) over (partition by orders_before > 0, date_trunc('month', signup_date))
            / count(*) over (partition by orders_before > 0, date_trunc('month', signup_date), experiment_group) as weight
    from assigned_users
)
cross join lateral (values
    (2, 'randomisation', 'ordered before launch %', 100 * (orders_before > 0)::int, 1),
    (3, 'randomisation', 'orders before launch per user', orders_before, 1),
    (4, 'randomisation', 'AOV before launch', gmv_before, orders_before),
    (5, 'randomisation', 'days since signup', date_diff('day', signup_date, date '2026-09-28'), 1),
    (6, 'randomisation', 'users in Bengaluru %', 100 * (city = 'Bengaluru')::int, 1),
    (7, 'randomisation', 'users in Mumbai %', 100 * (city = 'Mumbai')::int, 1),
    (8, 'randomisation', 'users in Gurugram %', 100 * (city = 'Gurugram')::int, 1),
    (9, 'randomisation', 'users in Hyderabad %', 100 * (city = 'Hyderabad')::int, 1),
    (10, 'randomisation', 'delivery fee per night order', night_fees, night_orders),
    (11, 'effect', 'night conversion %', 100 * (night_orders > 0)::int, 1),
    (12, 'effect', 'night orders per user', night_orders, 1),
    (13, 'effect', 'night orders per user, same mix of users', weight * night_orders, weight),
    (14, 'effect', 'night orders per night customer', night_orders, (night_orders > 0)::int),
    (15, 'effect', 'AOV per night order', night_gmv, night_orders),
    (16, 'effect', 'margin per night order before store cost', night_margin_before_store, night_orders),
    (17, 'effect', 'margin per night order', night_margin, night_orders),
    (18, 'effect', 'night margin per user before store cost', night_margin_before_store, 1),
    (19, 'effect', 'night and day margin per user before store cost', night_margin_before_store + day_margin, 1),
    (20, 'effect', 'day orders per user', day_orders, 1),
    (21, 'effect', 'on-time % of night orders', 100 * night_on_time, night_orders),
    (30, 'novelty', 'night orders per user, weeks 1-2', night_orders_weeks_1_2, 1),
    (31, 'novelty', 'night orders per user, weeks 7-8', night_orders_weeks_7_8, 1),
    (32, 'novelty', 'night margin per user before store cost, weeks 1-2', night_margin_weeks_1_2, 1),
    (33, 'novelty', 'night margin per user before store cost, weeks 7-8', night_margin_weeks_7_8, 1),
    (34, 'novelty', 'ordered at night in both week 7 and week 8 %', 100 * (night_weeks_7_8 = 2)::int, 1)
) as m(line, section, metric, top, bottom)
union all
-- Lines 22 to 29. Each user gets a row for every week, so a week without night orders counts as 0.
select u.experiment_group, 21 + w.week, 'novelty', 'night orders per user, week ' || w.week, count(s.order_id), 1
from assigned_users u
cross join range(1, 9) w(week)
left join since_launch s on s.customer_id = u.customer_id and s.week = w.week and s.is_night
group by u.experiment_group, u.customer_id, w.week;

create table experiment as
with averages as (
    select *, sum(top) over one_group / sum(bottom) over one_group as average
    from metrics
    window one_group as (partition by line, experiment_group)
),
group_averages as (
    select
        line, section, metric, experiment_group,
        any_value(average) as average,
        -- The standard error counts users, not orders, because users were drawn into the groups, not orders.
        stddev(top - average * bottom) / sqrt(count(*)) / avg(bottom) as error
    from averages
    group by line, section, metric, experiment_group
    union all
    -- In a fair draw the gap between the two group sizes has a standard error of sqrt(all users).
    select 1, 'randomisation', 'users', experiment_group, count(*), sqrt(count(*))
    from assigned_users
    group by experiment_group
),
gaps as (
    select
        line, section, metric,
        any_value(average) filter (where experiment_group = 'free_delivery') as free_delivery,
        any_value(average) filter (where experiment_group = 'control') as control,
        free_delivery - control as difference,
        sqrt(sum(error ^ 2)) as error
    from group_averages
    group by line, section, metric
)
select
    line, section, metric,
    round(free_delivery, 4) as free_delivery,
    round(control, 4) as control,
    round(difference, 4) as difference,
    round(difference - 1.96 * error, 4) as ci_low,
    round(difference + 1.96 * error, 4) as ci_high,
    round(100 * difference / abs(control), 2) as lift_pct,
    round(2 * (1 - normal_cdf(abs(difference) / error)), 4) as p_value,
    -- With this many users, a real lift of this size would show up as more than chance 4 times out of 5.
    round(280 * error / abs(control), 2) as smallest_lift_pct
from gaps;

-- Why did free delivery lose money? Its users stopped paying for orders they would have placed anyway, and the extra ones earned little.
create table waiver_cost as
with averages as (
    select
        count(*) filter (where experiment_group = 'free_delivery') as users,
        avg(night_orders) filter (where experiment_group = 'free_delivery') as free_orders,
        avg(night_orders) filter (where experiment_group = 'control') as control_orders,
        avg(night_margin_before_store) filter (where experiment_group = 'free_delivery') as free_margin,
        avg(night_margin_before_store) filter (where experiment_group = 'control') as control_margin,
        avg(night_fees) filter (where experiment_group = 'control') as fees,
        (free_orders - control_orders) * free_margin / free_orders as extra
    from assigned_users
)
select line, part, round(amount, 2) as per_user, round(amount * users)::int as all_users
from averages
cross join lateral (values
    (1, 'delivery fees given up', -fees),
    (2, 'margin of the extra orders', extra),
    (3, 'small differences in baskets and discounts', free_margin - control_margin + fees - extra),
    (4, 'change in night margin before store cost', free_margin - control_margin)
) as parts(line, part, amount);

-- Which night orders lose the most? Every order counts twice: once by the size of its basket, once by its discount code.
create table night_order_types as
select
    type,
    if(delivery_fee = 0, 'free', 'Rs 25') as delivery,
    count(*) as orders,
    round(avg(gmv), 2) as order_value,
    round(avg(margin_before_store), 2) as margin_before_store,
    round(avg(margin), 2) as margin,
    round(sum(margin))::int as total_margin
from since_launch
cross join lateral (values
    (if(gmv < 300, 'basket under Rs 300', 'basket of Rs 300 or more')),
    (if(promo_code = 'NIGHT15', 'with the NIGHT15 code', 'without a code'))
) as types(type)
where is_night
group by type, delivery;
