-- Joins must not fan out or drop orders: fact row count == raw row count.
select (select count(*) from {{ ref('fct_orders') }}) as fact_rows,
       (select count(*) from {{ source('raw', 'orders') }}) as raw_rows
where fact_rows != raw_rows
