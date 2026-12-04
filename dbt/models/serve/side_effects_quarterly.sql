{{ config(location=var('serving_dir') ~ '/side_effects_quarterly.parquet') }}
-- FAERS cases per suspect drug and quarter first received.

select drug_key, quarter_start, cases
from {{ ref('fct_faers_drug_quarters') }}
order by drug_key, quarter_start
