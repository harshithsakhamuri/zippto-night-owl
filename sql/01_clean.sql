-- Turns raw_orders into one row per delivered order. Each step is its own table so its rows can be counted.

-- City and time go first: copies of an order can differ in both, so they only match once fixed.
create table fixed as
select
    * exclude (city, created_at, source_system),
    case
        when lower(trim(city)) in ('bengaluru', 'bangalore', 'blr') then 'Bengaluru'
        when lower(trim(city)) in ('mumbai', 'bombay') then 'Mumbai'
        when lower(trim(city)) in ('gurugram', 'gurgaon') then 'Gurugram'
        when lower(trim(city)) in ('hyderabad', 'hyd') then 'Hyderabad'
    end as city,
    case
        when created_at like '%Z' then created_at::timestamp + interval '5 hours 30 minutes'
        else created_at::timestamp
    end as created_ist
from raw_orders;

-- Fixed copies are identical in every column, so it does not matter which one is kept.
create table deduped as
select distinct on (order_id, status) * from fixed;

create table no_tests as
select * from deduped where not is_test;

create table no_cancelled as
select * from no_tests where status <> 'CANCELLED';

-- A refund is a separate negative row whose id is the order id plus '-R'.
create table refunds as
select replace(order_id, '-R', '') as order_id, -gmv as refund_amount, created_ist as refunded_ist
from no_cancelled
where status = 'REFUNDED';

create table orders as
select
    o.* exclude (status, is_test),
    hour(o.created_ist) < 4 as is_night,
    coalesce(r.refund_amount, 0) as refund_amount
from no_cancelled o
left join refunds r using (order_id)
where o.status = 'DELIVERED';

create table data_quality as
with counts as (
    select
        (select count(*) from raw_orders) as raw,
        (select count(*) from deduped) as deduped,
        (select count(*) from no_tests) as no_tests,
        (select count(*) from no_cancelled) as no_cancelled,
        (select count(*) from orders) as delivered
)
select 1 as step, 'UTC timestamps mixed with IST' as issue, 'add 5:30 to stamps ending in Z' as fix,
    (select count(*) from raw_orders where created_at like '%Z') as rows_affected,
    raw as rows_before, raw as rows_after
from counts
union all
select 2, 'city spelled ' || (select count(distinct city) from raw_orders) || ' ways', 'map to the 4 city names',
    (select count(*) from raw_orders where city not in ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    raw, raw
from counts
union all
select 3, 'duplicate rows', 'keep one row per order_id and status', raw - deduped, raw, deduped from counts
union all
select 4, 'test orders', 'drop rows flagged is_test', deduped - no_tests, deduped, no_tests from counts
union all
select 5, 'cancelled orders', 'drop status CANCELLED', no_tests - no_cancelled, no_tests, no_cancelled from counts
union all
select 6, 'refunds as negative rows', 'remove -R from the id and add the amount to its order',
    no_cancelled - delivered, no_cancelled, delivered
from counts
union all
select 7, 'refund dated in the other day/night period', 'count the refund under the order time',
    (select count(*) from orders join refunds using (order_id) where (hour(refunded_ist) < 4) <> is_night),
    delivered, delivered
from counts;
