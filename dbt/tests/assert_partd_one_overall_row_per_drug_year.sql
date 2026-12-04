-- Drug totals use the 'Overall' rows. If a drug ever had two in one year, its spend would
-- double. Returns each brand, generic and year with more or fewer than one.
select brand_name, generic_name, year, count(*) filter (where is_overall) as overall_rows
from {{ ref('stg_partd__spending_by_drug') }}
group by all
having count(*) filter (where is_overall) <> 1
