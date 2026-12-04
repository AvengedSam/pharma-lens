{{ config(location=var('serving_dir') ~ '/india_pharma_production.parquet') }}

select * from {{ ref('fct_pharma_production') }} order by base_year, month_start
