{{ config(location=var('serving_dir') ~ '/drugs.parquet') }}
-- Every drug with data in at least one published file. faers_cases is the PRR base for the
-- drug: cases with it as a suspect and at least one side effect.

select
    drug_key,
    drug_name,
    key_type,
    has_partd,
    has_medicaid,
    has_faers,
    is_essential_medicine_india,
    has_ceiling_price_india,
    partd_spend_latest_year_usd::double as partd_spend_latest_year_usd,
    faers_cases
from {{ ref('dim_drug') }}
where has_partd or has_medicaid or has_faers
   or is_essential_medicine_india or has_ceiling_price_india
order by drug_key
