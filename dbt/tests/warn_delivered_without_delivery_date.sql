{{ config(severity='warn') }}
select order_id from {{ ref('fct_orders') }}
where order_status = 'delivered' and delivered_at is null
