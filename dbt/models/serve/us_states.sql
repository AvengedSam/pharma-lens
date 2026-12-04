{{ config(location=var('serving_dir') ~ '/us_states.parquet') }}

select * from {{ ref('dim_us_state') }} order by state_code
