-- One index value per base year and month.

select base_year, month_start, count(*) as row_count
from {{ ref('stg_iip__pharma_monthly') }}
group by base_year, month_start
having count(*) > 1
