-- Medicare Part D drug cost per drug, state and year (state rows of the geography file,
-- the 50 states and DC). Drugs only.

select
    m.drug_key,
    g.year::integer                       as year,
    st.state_code,
    sum(g.total_drug_cost_usd)            as total_drug_cost_usd,
    sum(g.claims)                         as claims,
    sum(g.beneficiaries)                  as beneficiaries,
    sum(g.prescribers)                    as prescribers
from {{ ref('stg_partd__geography_by_drug') }} g
join {{ ref('int_partd__drug_name_map') }} m
  on m.brand_name = g.brand_name and m.generic_name = g.generic_name
join {{ ref('us_state_codes') }} st on st.state_fips = g.state_fips
where not g.is_national
  and m.drug_key is not null
group by 1, 2, 3
