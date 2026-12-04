-- Index of Industrial Production, manufacture of pharmaceuticals (MoSPI), by month. Two
-- base years overlap: 2011-12 to March 2026 and 2022-23 from April 2023. This is a
-- production volume index, not sales.

select
    base_year,
    month_start,
    index_value,
    growth_rate_pct
from {{ ref('stg_iip__pharma_monthly') }}
