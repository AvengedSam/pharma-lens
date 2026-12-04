-- Medicare Part D spending per drug, brand and year ("Overall" rows: the per-manufacturer
-- rows repeat the same spend). Drugs only: supplies and unmatched names are left out and
-- counted in qa_match_rates.

select
    m.drug_key,
    s.year,
    s.brand_name,
    s.generic_name,
    m.match_confidence,
    s.total_spending_usd,
    s.claims,
    s.beneficiaries,
    s.dosage_units
from {{ ref('stg_partd__spending_by_drug') }} s
join {{ ref('int_partd__drug_name_map') }} m
  on m.brand_name = s.brand_name and m.generic_name = s.generic_name
where s.is_overall
  and m.drug_key is not null
