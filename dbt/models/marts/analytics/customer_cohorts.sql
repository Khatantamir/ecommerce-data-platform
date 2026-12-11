-- Monthly acquisition cohorts and how many come back.
with orders as (
    select o.customer_unique_id,
           date_trunc('month', o.purchased_at) as order_month,
           date_trunc('month', c.first_order_at) as cohort_month
    from {{ ref('fct_orders') }} o
    join {{ ref('dim_customers') }} c using (customer_unique_id)
    where o.order_status not in ('canceled', 'unavailable')
),
sizes as (
    select cohort_month, count(distinct customer_unique_id) as cohort_size
    from orders group by 1
)
select
    strftime(o.cohort_month, '%Y-%m')                                  as cohort,
    date_diff('month', o.cohort_month, o.order_month)                   as months_since_first,
    count(distinct o.customer_unique_id)                                as active_customers,
    s.cohort_size,
    round(count(distinct o.customer_unique_id) / s.cohort_size, 4)      as retention
from orders o join sizes s using (cohort_month)
group by o.cohort_month, o.order_month, s.cohort_size
