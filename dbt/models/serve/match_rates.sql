{{ config(location=var('serving_dir') ~ '/match_rates.parquet') }}
-- How much of each source matched a drug.

select source, measure, total, matched, round(matched / nullif(total, 0), 6) as matched_share
from {{ ref('qa_match_rates') }}
