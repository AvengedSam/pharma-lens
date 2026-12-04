{{ config(location=var('serving_dir') ~ '/us_state_spend.parquet') }}
-- Medicare Part D drug cost per drug, state and year.

select drug_key, year, state_code, total_drug_cost_usd::double as total_drug_cost_usd, claims::bigint as claims
from {{ ref('fct_partd_state_spend') }}
order by drug_key, year, state_code
