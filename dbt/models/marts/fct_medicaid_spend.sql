-- Medicaid spending per drug and quarter, summed over state rows. Half of all rows are
-- suppressed by CMS (fewer than 11 prescriptions) and carry no measures: they are never
-- counted as zero, and the share of suppressed rows is kept next to every total.

select
    n.drug_key,
    u.year,
    u.quarter,
    sum(u.prescriptions)                                  as prescriptions,
    sum(u.units_reimbursed)                               as units_reimbursed,
    sum(u.total_reimbursed_usd)                           as total_reimbursed_usd,
    count(*)                                              as state_rows,
    count(*) filter (where u.is_suppressed)               as suppressed_state_rows
from {{ ref('stg_medicaid__utilization') }} u
join {{ ref('int_drug__ndc_map') }} n on n.ndc = u.ndc
where not u.is_national_total
group by 1, 2, 3
