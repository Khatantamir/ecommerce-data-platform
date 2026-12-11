-- ~1M rows with many coordinates per zip prefix: collapse to one centroid.
select
    lpad(geolocation_zip_code_prefix, 5, '0') as zip_prefix,
    -- rounded: float sums are not associative, so parallel aggregation
    -- would otherwise make the warehouse non-reproducible in the last digit
    round(avg(cast(geolocation_lat as double)), 6) as lat,
    round(avg(cast(geolocation_lng as double)), 6) as lng,
    count(*)                                  as source_points
from {{ source('raw', 'geolocation') }}
group by 1
