-- The 12 business questions. build.py runs each query and saves it with its answer in data/clean/answers.csv.

-- Q1. How many delivered orders are there after cleaning (all 16 weeks)?
select count(*) from orders;

-- Q2. What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
select city, round(sum(gmv - refund_amount), 2) as net_gmv
from since_launch
group by city
order by net_gmv desc;

-- Q3. What share of orders since launch are night orders (%)?
select round(100 * avg(is_night::int), 2) from since_launch;

-- Q4. What is the average order value (GMV) of night orders and of day orders since launch?
select period, round(avg(gmv), 2)
from since_launch
group by period
order by period desc;

-- Q5. What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?
select period, round(100 * avg((delivered_minutes <= promised_minutes)::int), 2)
from since_launch
group by period
order by period desc;

-- Q6. What is the contribution margin per order for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?
-- margin = 22% of (GMV - discount) + delivery fee - rider - packaging - night store cost, worked out in 02_margins.sql
select period, round(avg(margin), 2)
from since_launch
group by period
order by period desc;

-- Q7. Which city has the most negative contribution margin per night order?
select city, round(avg(margin), 2) as margin_per_order
from since_launch
where is_night
group by city
order by margin_per_order
limit 1;

-- Q8. What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?
with customers as (
    select count(*) as night_orders from since_launch where is_night group by customer_id
)
select round(100 * avg((night_orders >= 2)::int), 2) from customers;

-- Q9. What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?
select period, round(100 * sum(refund_amount) / sum(gmv), 2)
from since_launch
group by period
order by period desc;

-- Q10. How many duplicate order rows did you remove?
-- 17 of them are copies of test orders, so the count is 3,685 if test orders are dropped first.
select count(*) - (select count(*) from deduped) from raw_orders;

-- Q11. How many raw rows have timestamps stamped in UTC?
select count(*) from raw_orders where created_at like '%Z';

-- Q12. Experiment: how many night orders per assigned user did the free-delivery group and the control group place since launch, and what is the % lift?
with users as (
    -- one row per assigned user; those who never ordered at night count as 0
    select experiment_group, count(order_id) as night_orders
    from raw_experiment_assignment
    left join (select customer_id, order_id from since_launch where is_night) using (customer_id)
    group by experiment_group, customer_id
),
averages as (
    select
        avg(night_orders) filter (where experiment_group = 'free_delivery') as free_delivery,
        avg(night_orders) filter (where experiment_group = 'control') as control
    from users
)
select 'free_delivery', round(free_delivery, 4) from averages
union all
select 'control', round(control, 4) from averages
union all
select 'lift %', round(100 * (free_delivery / control - 1), 2) from averages;
