select
    p.category,
    strftime(i.purchased_at, '%Y-%m') as year_month,
    count(*)                          as items_sold,
    sum(i.price)                      as revenue,
    round(avg(i.freight_value / nullif(i.price, 0)), 3) as freight_to_price
from {{ ref('fct_order_items') }} i
join {{ ref('dim_products') }} p using (product_id)
group by 1, 2
