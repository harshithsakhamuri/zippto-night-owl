-- What would the same 8 weeks of nights have made with fewer night stores, or with the Rs 25 fee for everyone?

-- Every night order twice: as it happened, and as if all users had paid. Only the control group paid,
-- so in the second case each of its orders stands for the orders of all users in its city.
create table fee_cases as
with users as (
    select city, count(*) / count(*) filter (where experiment_group = 'control') as users_per_control_user
    from assigned_users
    group by city
)
select fee, s.city, s.store_id, s.customer_id, s.margin_before_store, s.margin - s.margin_after_refunds as refund_loss, s.refund_amount, s.discount,
    if(fee = 'Free for half the users', 1, users_per_control_user) as weight
from since_launch s
join assigned_users a using (customer_id)
join users u on u.city = s.city
cross join (values ('Free for half the users'), ('Rs 25 for all')) fees(fee)
where s.is_night and (fee = 'Free for half the users' or a.experiment_group = 'control');

-- The stores with the fewest night orders today close first, so a plan with 3 stores keeps places 1 to 3.
create table store_places as
select city, store_id, row_number() over (partition by city order by count(*) desc) as place
from since_launch
where is_night
group by city, store_id;

-- How far off a plan could be by chance. The unit is the user, as in the experiment, and users who never ordered count as 0.
-- The variance of a total is the number of users times the variance of one user, after refunds.
create table plan_spread as
with per_user as (
    select fee, u.city, u.customer_id, stores_open,
        coalesce(sum(weight * (margin_before_store - refund_loss)) filter (where place <= stores_open), 0) as stay,
        coalesce(sum(weight * (margin_before_store - refund_loss)) filter (where place > stores_open), 0) as move
    from assigned_users u
    cross join (values ('Free for half the users'), ('Rs 25 for all')) fees(fee)
    cross join range(1, 5) plans(stores_open)
    left join fee_cases f using (customer_id, fee)
    left join store_places p on p.store_id = f.store_id
    where fee = 'Free for half the users' or u.experiment_group = 'control'
    group by fee, u.city, u.customer_id, stores_open
)
select fee, city, stores_open,
    round(count(*) * var_samp(stay)) as variance_stay,
    round(count(*) * var_samp(move)) as variance_move,
    round(count(*) * covar_samp(stay, move)) as covariance
from per_user
group by fee, city, stores_open;

-- One row per fee, city and number of stores left open.
-- "stay" is what the open stores sold themselves, "move" is what the closed stores sold.
create table store_plans as
select
    fee, city, stores_open,
    round(sum(weight) filter (where place <= stores_open), 1) as orders_stay,
    round(coalesce(sum(weight) filter (where place > stores_open), 0), 1) as orders_move,
    round(sum(weight * margin_before_store) filter (where place <= stores_open), 2) as margin_stay,
    round(coalesce(sum(weight * margin_before_store) filter (where place > stores_open), 0), 2) as margin_move,
    round(sum(weight * refund_loss) filter (where place <= stores_open), 2) as refund_loss_stay,
    round(coalesce(sum(weight * refund_loss) filter (where place > stores_open), 0), 2) as refund_loss_move,
    56 * stores_open as store_nights,
    store_nights * any_value(night_store_cost_per_store_per_night_inr) as store_cost,
    round(orders_stay / store_nights, 1) as orders_per_store_night,
    round(store_cost / (margin_stay - refund_loss_stay) * orders_stay / store_nights, 1) as orders_needed,
    any_value(variance_stay) as variance_stay,
    any_value(variance_move) as variance_move,
    any_value(covariance) as covariance
from fee_cases
join store_places using (city, store_id)
cross join range(1, 5) plans(stores_open)
join plan_spread using (fee, city, stores_open)
cross join raw_cost_sheet
group by fee, city, stores_open;

-- How much of the cost of the closed stores must really stop? For the Rs 25 fee with 3 stores each in Bengaluru and Mumbai,
-- after refunds: to break even, and to do better than the fee alone with all 16 stores.
create table closing_risk as
with totals as (
    select
        sum(margin_stay - refund_loss_stay - store_cost) filter (where stores_open = 4) as fee_alone,
        sum(margin_stay - refund_loss_stay - store_cost) filter (where in_plan) as if_none_move,
        sum(margin_move - refund_loss_move) filter (where in_plan) as from_moved_orders,
        sum(store_cost) filter (where stores_open = 4) - sum(store_cost) filter (where in_plan) as closed_cost
    from (select *, stores_open = 3 and city in ('Bengaluru', 'Mumbai') as in_plan from store_plans)
    where fee = 'Rs 25 for all'
)
select
    moved_pct,
    round(if_none_move + moved_pct / 100 * from_moved_orders)::int as six_stores,
    round(fee_alone)::int as fee_alone,
    round(100 * (1 - six_stores / closed_cost), 1) as saved_to_break_even_pct,
    round(100 * (1 - (six_stores - fee_alone) / closed_cost), 1) as saved_to_beat_fee_alone_pct
from totals
cross join (values (0), (50), (100)) moves(moved_pct);

-- The cost sheet charges Zippto only 22% of every refund and discount, as if the supplier carried the rest.
-- What would the fee alone and the six stores make if Zippto carried them in full?
create table who_pays as
with amounts as (
    select
        line, zippto_pays, place,
        city in ('Bengaluru', 'Mumbai') as in_plan,
        weight * (margin_before_store - refund_loss
            - (1 - gross_margin_on_goods) * (all_refunds * refund_amount + all_discounts * discount)) as amount,
        56 * night_store_cost_per_store_per_night_inr as cost_per_store
    from fee_cases
    join store_places using (city, store_id)
    cross join raw_cost_sheet
    cross join (values
        (1, '22% of both, as in the cost sheet', 0, 0),
        (2, 'refunds in full', 1, 0),
        (3, 'discounts in full', 0, 1),
        (4, 'both in full', 1, 1)
    ) as cases(line, zippto_pays, all_refunds, all_discounts)
    where fee = 'Rs 25 for all'
),
totals as (
    select
        line, zippto_pays,
        sum(amount) - 16 * any_value(cost_per_store) as fee_alone,
        sum(amount) filter (where in_plan and place <= 3) - 6 * any_value(cost_per_store) as if_none_move,
        sum(amount) filter (where in_plan and place > 3) as from_moved_orders
    from amounts
    group by line, zippto_pays
)
select
    line, zippto_pays,
    round(fee_alone)::int as fee_alone,
    round(if_none_move)::int as none_move,
    round(if_none_move + from_moved_orders / 2)::int as half_move,
    round(if_none_move + from_moved_orders)::int as all_move
from totals;

-- What is at risk by day where nights close? The day margin of each city's night customers, next to what its nights
-- would make with the Rs 25 fee and all 4 stores. Both are after refunds.
create table night_customers as
select
    city,
    count(distinct customer_id) as customers,
    round(sum(margin_after_refunds) filter (where not is_night))::int as day_margin,
    any_value(round(margin_stay - refund_loss_stay - p.store_cost)::int) as night_result
from since_launch s
join store_plans p using (city)
where fee = 'Rs 25 for all' and stores_open = 4 and customer_id in (select customer_id from since_launch where is_night)
group by city;

-- Do night customers stick to one store? Each night order against the same customer's night order before it.
create table store_choice as
select count(*) as repeat_orders, round(100 * avg((store_id = store_before)::int), 2) as same_store_pct
from (
    select store_id, lag(store_id) over (partition by customer_id order by created_ist, order_id) as store_before
    from since_launch
    where is_night
)
where store_before is not null;
