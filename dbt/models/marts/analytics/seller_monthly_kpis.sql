select
    i.seller_id,
    strftime(i.purchased_at, '%Y-%m')                      as year_month,
    count(distinct i.order_id)                             as orders,
    sum(i.price)                                           as gmv,
    round(avg(o.review_score), 2)                          as avg_review,
    round(avg(case when o.is_late then 1.0 else 0 end), 3) as late_rate
from {{ ref('fct_order_items') }} i
join {{ ref('fct_orders') }} o using (order_id)
where o.order_status not in ('canceled', 'unavailable')
group by 1, 2
