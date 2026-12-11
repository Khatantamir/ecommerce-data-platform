{{ config(severity='warn') }}
-- Known source issue: some orders are paid a different amount than
-- items + freight (vouchers, partial refunds). Flagged, not dropped.
select order_id, payment_value, items_value, freight_value
from {{ ref('fct_orders') }}
where payment_mismatch and order_status = 'delivered'
