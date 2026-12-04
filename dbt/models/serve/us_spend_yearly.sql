{{ config(location=var('serving_dir') ~ '/us_spend_yearly.parquet') }}
-- Medicare Part D and Medicaid spending per drug and year. Part D is summed over brands;
-- beneficiaries are left out because a person on two brands of one drug would count twice.
-- Medicaid totals cover unsuppressed rows only; medicaid_suppressed_share says how much is
-- hidden, and medicaid_quarters is under 4 for a year still in progress.

with partd as (
    select drug_key, year,
           sum(total_spending_usd)::double as partd_spending_usd,
           sum(claims)::bigint     as partd_claims
    from {{ ref('fct_partd_spend') }}
    group by 1, 2
),

medicaid as (
    select drug_key, year,
           sum(total_reimbursed_usd)::double                             as medicaid_reimbursed_usd,
           sum(prescriptions)::bigint                                    as medicaid_prescriptions,
           round(sum(suppressed_state_rows) / sum(state_rows), 4)        as medicaid_suppressed_share,
           count(distinct quarter)::integer                              as medicaid_quarters
    from {{ ref('fct_medicaid_spend') }}
    group by 1, 2
)

select
    coalesce(p.drug_key, m.drug_key) as drug_key,
    coalesce(p.year, m.year)         as year,
    p.partd_spending_usd,
    p.partd_claims,
    m.medicaid_reimbursed_usd,
    m.medicaid_prescriptions,
    m.medicaid_suppressed_share,
    m.medicaid_quarters
from partd p
full join medicaid m on m.drug_key = p.drug_key and m.year = p.year
order by 1, 2
