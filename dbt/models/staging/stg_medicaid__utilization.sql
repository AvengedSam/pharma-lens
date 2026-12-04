-- One row per state, NDC, quarter and utilization type (fee-for-service or managed care).
-- State 'XX' is CMS's national total: kept here, flagged, and left out downstream.
-- Suppressed rows (fewer than 11 prescriptions) have every measure blank: they stay null, never zero.

select
    upper(trim(state))                                   as state_code,
    state = 'XX'                                         as is_national_total,
    lpad(trim(ndc), 11, '0')                             as ndc,
    trim(product_name)                                   as product_name_truncated,
    -- landing renames the reserved words Year and Quarter to _year and _quarter
    try_cast(_year as integer)                           as year,
    try_cast(_quarter as integer)                        as quarter,
    upper(trim(utilization_type))                        as utilization_type,
    lower(trim(suppression_used)) = 'true'               as is_suppressed,
    try_cast(units_reimbursed as decimal(18, 3))         as units_reimbursed,
    try_cast(number_of_prescriptions as bigint)          as prescriptions,
    try_cast(total_amount_reimbursed as decimal(18, 2))  as total_reimbursed_usd,
    try_cast(medicaid_amount_reimbursed as decimal(18, 2))     as medicaid_reimbursed_usd,
    try_cast(non_medicaid_amount_reimbursed as decimal(18, 2)) as non_medicaid_reimbursed_usd,
    _source_file
from {{ source('lake', 'medicaid_sdud') }}
