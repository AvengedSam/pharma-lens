{{ config(location=var('serving_dir') ~ '/india_essential_medicines.parquet') }}

select * from {{ ref('fct_india_essential_medicines') }} order by section_number, medicine
