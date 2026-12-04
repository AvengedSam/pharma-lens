-- One row per drug (int_drug__drugs), with what each source holds for it. Used to rank
-- search results and to say on the drug page which sections have data.

with partd as (
    select drug_key, sum(total_spending_usd) filter (where year = (select max(year) from {{ ref('fct_partd_spend') }})) as partd_spend_latest_year_usd
    from {{ ref('fct_partd_spend') }}
    group by 1
),

partd_states as (
    -- a few drugs appear only in the state file
    select distinct drug_key from {{ ref('fct_partd_state_spend') }}
),

medicaid as (
    select distinct drug_key from {{ ref('fct_medicaid_spend') }}
),

faers as (
    -- cases with the drug as a suspect and at least one side effect: the PRR base
    select drug_key, count(*) as faers_cases
    from {{ ref('int_faers__case_drugs') }}
    where caseid in (select caseid from {{ ref('int_faers__case_reactions') }})
    group by 1
),

nlem as (
    select distinct drug_key from {{ ref('fct_india_essential_medicines') }}
),

nppa as (
    select distinct drug_key from {{ ref('fct_india_ceiling_prices') }}
)

select
    d.drug_key,
    d.drug_name,
    d.key_type,
    d.ingredient_count,
    p.drug_key is not null or ps.drug_key is not null as has_partd,
    md.drug_key is not null                as has_medicaid,
    f.drug_key is not null                 as has_faers,
    nl.drug_key is not null                as is_essential_medicine_india,
    np.drug_key is not null                as has_ceiling_price_india,
    coalesce(p.partd_spend_latest_year_usd, 0) as partd_spend_latest_year_usd,
    coalesce(f.faers_cases, 0)             as faers_cases
from {{ ref('int_drug__drugs') }} d
left join partd p using (drug_key)
left join partd_states ps using (drug_key)
left join medicaid md using (drug_key)
left join faers f using (drug_key)
left join nlem nl using (drug_key)
left join nppa np using (drug_key)
