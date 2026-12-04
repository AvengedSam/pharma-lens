-- The state rows of each PIB release must add up to the total the release states.

with stated(release, stated_total_crore) as (
    values ('pib_2203000', 6290.23)
),

summed as (
    select release, sum(sales_crore_inr) as summed_crore
    from {{ ref('stg_janaushadhi__sales') }}
    where not is_total_row
    group by release
)

select s.release, s.stated_total_crore, m.summed_crore
from stated s
left join summed m using (release)
where m.summed_crore is null or abs(m.summed_crore - s.stated_total_crore) > 0.5
