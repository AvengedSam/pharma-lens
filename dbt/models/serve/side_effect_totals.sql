{{ config(location=var('serving_dir') ~ '/side_effect_totals.parquet') }}
-- One row: the size of the FAERS case base behind every PRR, and the period it covers.

select
    max(f.total_cases)                                   as total_cases,
    (select min(quarter_start) from {{ ref('fct_faers_drug_quarters') }}) as first_quarter_start,
    (select max(quarter_start) from {{ ref('fct_faers_drug_quarters') }}) as last_quarter_start,
    (select count(*) from {{ ref('int_faers__published_terms') }})       as published_terms
from {{ ref('fct_faers_drug_reactions') }} f
