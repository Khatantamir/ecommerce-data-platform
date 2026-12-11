select
    p.product_id,
    coalesce(t.product_category_name_english, p.product_category_name, 'unknown') as category,
    p.product_category_name is null                                              as category_missing,
    cast(p.product_photos_qty as integer)   as photos_qty,
    cast(p.product_weight_g as integer)     as weight_g,
    cast(p.product_length_cm as integer)    as length_cm,
    cast(p.product_height_cm as integer)    as height_cm,
    cast(p.product_width_cm as integer)     as width_cm
from {{ source('raw', 'products') }} p
left join {{ source('raw', 'category_translation') }} t
    on p.product_category_name = t.product_category_name  -- DuckDB strips the UTF-8 BOM in that file
