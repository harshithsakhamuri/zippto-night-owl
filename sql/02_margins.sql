-- Works out the margin of every order since launch, then the average per order by hour band and city.

create table since_launch as
select
    o.*,
    if(is_night, 'night', 'day') as period,
    date_diff('day', date '2026-09-28', created_ist) // 7 + 1 as week,
    case
        when r.hour < 2 then '00:00-02:00'
        when r.hour < 4 then '02:00-04:00'
        when r.hour < 12 then '04:00-12:00'
        when r.hour < 17 then '12:00-17:00'
        when r.hour < 22 then '17:00-22:00'
        else '22:00-24:00'
    end as hour_band,
    gross_margin_on_goods * (gmv - discount) + delivery_fee as net_revenue,
    rider_cost_per_order as rider_cost,
    packaging_cost_per_order as packaging,
    net_revenue - rider_cost - packaging as margin_before_store,
    -- Each night order pays an equal share of the cost of its own store on its own night.
    if(
        is_night,
        night_store_cost_per_store_per_night_inr / count(*) over (partition by store_id, created_ist::date, is_night),
        0
    ) as store_cost,
    margin_before_store - store_cost as margin,
    margin - gross_margin_on_goods * refund_amount as margin_after_refunds
from orders o
join raw_cost_rider_by_hour r on r.hour = hour(created_ist)
cross join raw_cost_sheet
where created_ist >= '2026-09-28';

-- cube adds the totals: every city and hour band, each city, each hour band, and the whole night or day.
create table margins as
select
    period,
    coalesce(hour_band, 'all') as hour_band,
    coalesce(city, 'all') as city,
    count(*) as orders,
    round(avg(gmv), 2) as gmv,
    round(avg(discount), 2) as discount,
    round(avg(delivery_fee), 2) as delivery_fee,
    round(avg(net_revenue), 2) as net_revenue,
    round(avg(rider_cost), 2) as rider_cost,
    round(avg(packaging), 2) as packaging,
    round(avg(margin_before_store), 2) as margin_before_store,
    round(avg(store_cost), 2) as store_cost,
    round(avg(margin), 2) as margin,
    round(avg(margin_after_refunds), 2) as margin_after_refunds
from since_launch
group by period, cube (hour_band, city);

-- What would nights need to pay for their stores? One row per store and night first: each has to earn its store cost.
-- Every "needed" is the level that would do it alone, with everything else as it was.
create table break_even as
with store_nights as (
    select city, count(*) as orders, sum(gmv) as gmv, sum(delivery_fee) as fees,
        sum(margin_before_store) as earned, sum(store_cost) as store_cost, sum(margin) as margin
    from since_launch
    where is_night
    group by city, store_id, created_ist::date
)
select
    coalesce(city, 'all') as city,
    count(*) as store_nights,
    count(*) filter (where margin < 0) as nights_at_a_loss,
    round(avg(earned), 2) as earned_per_store_night,
    round(avg(orders), 2) as orders_per_store_night,
    round(avg(orders) * sum(store_cost) / sum(earned), 2) as orders_needed,
    round(100 * (sum(store_cost) / sum(earned) - 1), 1) as more_orders_pct,
    round(sum(gmv) / sum(orders), 2) as order_value,
    round((sum(gmv) - sum(margin) / any_value(gross_margin_on_goods)) / sum(orders), 2) as order_value_needed,
    round(sum(fees) / sum(orders), 2) as delivery_fee,
    round((sum(fees) - sum(margin)) / sum(orders), 2) as delivery_fee_needed
from store_nights
cross join raw_cost_sheet
group by cube (city);
