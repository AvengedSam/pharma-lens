-- Jan Aushadhi store sales by state and financial year (PIB release of a Lok Sabha reply).
-- These are sales through the government's generic medicine stores only, not India's drug
-- sales.

select
    state,
    financial_year,
    financial_year_start,
    sales_crore_inr,
    release,
    released_on
from {{ ref('stg_janaushadhi__sales') }}
where not is_total_row
