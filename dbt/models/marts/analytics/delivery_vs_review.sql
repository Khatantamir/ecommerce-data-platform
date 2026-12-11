-- Does late delivery drive bad reviews? Delivered, reviewed orders only.
with o as (
    select *,
        case when not is_late then '0 on time'
             when days_late <= 3 then '1 late 1-3 days'
             when days_late <= 7 then '2 late 4-7 days'
             when days_late <= 14 then '3 late 8-14 days'
             else '4 late 15+ days' end as lateness
    from {{ ref('fct_orders') }}
    where order_status = 'delivered' and delivered_at is not null and review_score is not null
)
select
    lateness,
    count(*)                                             as orders,
    round(avg(review_score), 2)                          as avg_review,
    round(avg(case when review_score <= 2 then 1.0 else 0 end), 3) as share_1_2_stars
from o
group by 1
order by 1
