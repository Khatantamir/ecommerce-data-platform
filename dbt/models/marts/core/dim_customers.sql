-- One row per real customer (customer_unique_id), with lifetime facts.
with orders as (
    select c.customer_unique_id, o.order_id, o.purchased_at, c.state, c.city, c.zip_prefix
    from {{ ref('stg_orders') }} o
    join {{ ref('stg_customers') }} c using (customer_id)
),
latest as (
    select customer_unique_id,
           arg_max(state, purchased_at)      as state,
           arg_max(city, purchased_at)       as city,
           arg_max(zip_prefix, purchased_at) as zip_prefix,
           min(purchased_at)                 as first_order_at,
           max(purchased_at)                 as last_order_at,
           count(distinct order_id)          as lifetime_orders
    from orders
    group by 1
)
select l.*, g.lat, g.lng, l.lifetime_orders > 1 as is_repeat_customer
from latest l
left join {{ ref('stg_geolocation') }} g using (zip_prefix)
