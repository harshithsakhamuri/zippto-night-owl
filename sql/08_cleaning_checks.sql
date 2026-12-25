-- Were the fixes in 01_clean.sql right, and what would each mistake have done to the night margin?

-- Four checks on the fixes. Every row checked should pass.
create table cleaning_checks as
select 1 as line, 'Entry logged by both systems: same second once the UTC stamp is fixed' as proof,
    count(*) as rows_checked, count(*) filter (where app_time = pos_time + interval '5 hours 30 minutes') as rows_passed
from (
    select
        max(created_at::timestamp) filter (where source_system = 'app') as app_time,
        max(created_at::timestamp) filter (where source_system = 'legacy_pos') as pos_time
    from raw_orders
    group by order_id, status
)
where app_time is not null and pos_time is not null
union all
select 2, 'Refund: finds its order once -R is removed, exactly 6 hours before it',
    count(*), count(*) filter (where refunded_ist = created_ist + interval '6 hours')
from refunds
left join orders using (order_id)
union all
select 3, 'Duplicate removed: the same as the row kept in every column once city and time are fixed',
    count(*) - (select count(*) from deduped), count(*) - (select count(*) from (select distinct * from fixed))
from fixed
union all
select 4, 'Night order: placed after the launch', count(*), count(*) filter (where created_ist >= '2026-09-28')
from orders
where is_night;

-- The cleaning once more for each mistake, with every other step done right.
create table cleaning_mistakes as
with versions as (
    select 1 as line, 'None, as published' as mistake, 56 as nights, created_ist, gmv, discount, delivery_fee
    from orders
    union all
    -- An order that the app logged too keeps its right time.
    select 2, 'UTC times read as IST', 56,
        if(order_id in (select order_id from raw_orders where source_system = 'app'), created_ist, created_ist - interval '5 hours 30 minutes'),
        gmv, discount, delivery_fee
    from orders
    union all
    select 3, 'Duplicate rows kept', 56, created_ist, o.gmv, o.discount, o.delivery_fee
    from orders o
    join raw_orders r using (order_id)
    where r.status = 'DELIVERED'
    union all
    select 4, 'Only identical rows removed', 56, created_ist, o.gmv, o.discount, o.delivery_fee
    from orders o
    join (select distinct * from raw_orders) r using (order_id)
    where r.status = 'DELIVERED'
    union all
    select 5, 'Test orders kept', 56, created_ist, gmv, discount, delivery_fee
    from deduped
    where status = 'DELIVERED'
    union all
    select 6, 'Cancelled orders kept', 56, created_ist, gmv, discount, delivery_fee
    from no_tests
    where status <> 'REFUNDED'
    union all
    select 7, '23 November, which has only refunds, counted as a night', 57, created_ist, gmv, discount, delivery_fee
    from orders
),
priced as (
    select
        line,
        mistake,
        hour(created_ist) < 4 as is_night,
        created_ist >= '2026-09-28' as launched,
        gross_margin_on_goods * (gmv - discount) + delivery_fee - rider_cost_per_order - packaging_cost_per_order as margin_before_store,
        16 * nights * night_store_cost_per_store_per_night_inr as store_cost
    from versions
    join raw_cost_rider_by_hour r on r.hour = hour(created_ist)
    cross join raw_cost_sheet
)
select
    line,
    mistake,
    count(*) as delivered_orders,
    count(*) filter (where is_night and not launched) as night_orders_before_launch,
    count(*) filter (where is_night and launched) as night_orders,
    round(100 * night_orders / count(*) filter (where launched), 2) as night_share_pct,
    round((sum(margin_before_store) filter (where is_night and launched) - any_value(store_cost)) / night_orders, 2) as night_margin
from priced
group by line, mistake;
