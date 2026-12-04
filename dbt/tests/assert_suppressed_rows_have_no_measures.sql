-- Suppressed Medicaid rows must carry no numbers; if CMS ever fills them we want to know.
select *
from {{ ref('stg_medicaid__utilization') }}
where is_suppressed
  and coalesce(prescriptions, total_reimbursed_usd, units_reimbursed) is not null
