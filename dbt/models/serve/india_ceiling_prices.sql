{{ config(location=var('serving_dir') ~ '/india_ceiling_prices.parquet') }}

select * replace (ceiling_price_inr::double as ceiling_price_inr)
from {{ ref('fct_india_ceiling_prices') }}
order by sl_no
