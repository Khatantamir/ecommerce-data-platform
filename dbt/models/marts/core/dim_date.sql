select
    cast(d as date)                       as date_day,
    cast(strftime(d, '%Y%m%d') as integer) as date_key,
    year(d)                               as year,
    month(d)                              as month,
    strftime(d, '%Y-%m')                  as year_month,
    quarter(d)                            as quarter,
    isodow(d)                             as iso_weekday,
    isodow(d) in (6, 7)                   as is_weekend
from range(date '2016-01-01', date '2019-01-01', interval 1 day) t(d)
