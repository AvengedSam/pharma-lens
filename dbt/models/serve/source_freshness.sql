{{ config(location=var('serving_dir') ~ '/source_freshness.parquet') }}

select * from {{ ref('qa_source_freshness') }}
