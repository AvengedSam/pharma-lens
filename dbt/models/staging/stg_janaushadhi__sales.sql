-- Jan Aushadhi sales at MRP, by state or union territory and financial year (April to March).
-- These are sales through Jan Aushadhi Kendras only: never label them as India's drug sales.

select
    state,
    financial_year,
    cast(left(financial_year, 4) as integer)        as financial_year_start,
    cast(sales_crore_inr as decimal(12, 4))         as sales_crore_inr,
    is_total_row = 'true'                           as is_total_row,
    release,
    cast(released_on as date)                       as released_on,
    url                                             as release_url,
    _source_file
from {{ source('lake', 'janaushadhi_sales') }}
