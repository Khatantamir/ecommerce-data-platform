{{ config(materialized='incremental', unique_key='order_item_key',
          incremental_strategy='delete+insert', on_schema_change='fail') }}
-- Item grain, built incrementally: each run only processes load batches that
-- are not in the table yet (plus the latest one again, to absorb late rows).
with items as (
    select * from {{ ref('stg_order_items') }}
    {% if is_incremental() %}
    where load_batch >= (select max(load_batch) from {{ this }})
    {% endif %}
)
select
    i.order_item_key,
    i.order_id,
    i.order_item_id,
    i.product_id,
    i.seller_id,
    c.customer_unique_id,
    o.purchased_at,
    i.price,
    i.freight_value,
    -- great-circle distance seller -> customer
    round(2 * 6371 * asin(sqrt(
        pow(sin(radians(cg.lat - sg.lat) / 2), 2) +
        cos(radians(sg.lat)) * cos(radians(cg.lat)) *
        pow(sin(radians(cg.lng - sg.lng) / 2), 2))), 1) as shipping_distance_km,
    i.load_batch
from items i
join {{ ref('stg_orders') }} o using (order_id)
join {{ ref('stg_customers') }} c on c.customer_id = o.customer_id
left join {{ ref('stg_geolocation') }} cg on cg.zip_prefix = c.zip_prefix
left join {{ ref('stg_sellers') }} s on s.seller_id = i.seller_id
left join {{ ref('stg_geolocation') }} sg on sg.zip_prefix = s.zip_prefix
