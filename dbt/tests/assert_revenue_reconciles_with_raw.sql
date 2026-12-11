-- Item revenue in the warehouse equals the source, to the cent.
select fact_revenue, raw_revenue
from (select (select sum(price) from {{ ref('fct_order_items') }}) as fact_revenue,
             (select sum(cast(price as decimal(12, 2))) from {{ source('raw', 'order_items') }}) as raw_revenue)
where abs(fact_revenue - raw_revenue) > 0.01
