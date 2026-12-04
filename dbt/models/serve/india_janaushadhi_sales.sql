{{ config(location=var('serving_dir') ~ '/india_janaushadhi_sales.parquet') }}

select * replace (sales_crore_inr::double as sales_crore_inr)
from {{ ref('fct_janaushadhi_sales') }}
order by financial_year_start, state
