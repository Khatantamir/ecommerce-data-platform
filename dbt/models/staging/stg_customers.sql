-- customer_id is per order; customer_unique_id identifies the person.
select
    customer_id,
    customer_unique_id,
    lpad(customer_zip_code_prefix, 5, '0') as zip_prefix,
    lower(trim(customer_city))             as city,
    upper(customer_state)                  as state
from {{ source('raw', 'customers') }}
