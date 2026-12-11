-- Order grain. Money, delivery performance and satisfaction in one row.
select
    o.order_id,
    c.customer_unique_id,
    o.order_status,
    o.purchased_at,
    cast(strftime(o.purchased_at, '%Y%m%d') as integer)        as purchase_date_key,
    coalesce(i.item_count, 0)                                  as item_count,
    i.seller_count,
    i.items_value,
    i.freight_value,
    p.payment_value,
    p.main_payment_type,
    p.max_installments,
    -- 443 orders in the source are paid more/less than items + freight
    abs(coalesce(p.payment_value, 0) - coalesce(i.items_value + i.freight_value, 0)) > 0.01
                                                               as payment_mismatch,
    o.delivered_at,
    o.estimated_delivery_at,
    date_diff('day', o.purchased_at, o.delivered_at)           as delivery_days,
    date_diff('day', o.purchased_at, o.estimated_delivery_at)  as promised_days,
    case when o.delivered_at is not null
         then o.delivered_at > o.estimated_delivery_at + interval 1 day end
                                                               as is_late,
    greatest(date_diff('day', o.estimated_delivery_at, o.delivered_at), 0) as days_late,
    r.review_score,
    r.comment is not null                                      as has_review_comment,
    o.load_batch
from {{ ref('stg_orders') }} o
join {{ ref('stg_customers') }} c using (customer_id)
left join {{ ref('int_order_items_agg') }} i using (order_id)
left join {{ ref('int_order_payments') }} p using (order_id)
left join {{ ref('stg_order_reviews') }} r using (order_id)
