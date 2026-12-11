{{ config(severity='warn') }}
select product_id from {{ ref('dim_products') }} where category_missing
