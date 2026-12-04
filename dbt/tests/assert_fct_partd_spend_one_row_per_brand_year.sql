-- One Part D row per brand, generic name and year: the join to the name map must not
-- duplicate spend.

select year, brand_name, generic_name, count(*) as rows
from {{ ref('fct_partd_spend') }}
group by 1, 2, 3
having count(*) > 1
