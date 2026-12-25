-- One row per order since launch, with only the columns the dashboard shows or filters on.
create table dashboard as
select
    s.order_id, s.customer_id, s.store_id, s.city, s.created_ist, s.week, s.period, s.hour_band, a.experiment_group,
    s.gmv, s.discount, s.delivery_fee, s.net_revenue, s.rider_cost, s.packaging, s.margin_before_store, s.store_cost, s.margin,
    s.delivered_minutes <= s.promised_minutes as on_time,
    s.delivered_minutes <= 10 as within_10_minutes
from since_launch s
join raw_experiment_assignment a using (customer_id);
