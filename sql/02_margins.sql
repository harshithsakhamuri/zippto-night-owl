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
