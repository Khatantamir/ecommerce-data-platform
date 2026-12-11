-- The source re-uses some review_ids across orders and has orders with several
-- reviews. Keep one review per order: the most recently answered one.
with ranked as (
    select
        review_id,
        order_id,
        cast(review_score as integer)               as review_score,
        nullif(trim(review_comment_message), '')    as comment,
        cast(review_creation_date as timestamp)     as reviewed_at,
        cast(review_answer_timestamp as timestamp)  as answered_at,
        row_number() over (
            partition by order_id
            order by cast(review_answer_timestamp as timestamp) desc, review_id
        ) as rn
    from {{ source('raw', 'order_reviews') }}
)
select * exclude (rn) from ranked where rn = 1
