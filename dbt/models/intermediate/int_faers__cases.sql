-- One row per FAERS case: its latest version (highest case version, then latest FDA date),
-- with any case FDA deleted removed. This is FDA's recommended de-duplication.

with reports as (
    select * from {{ ref('stg_faers__reports') }}
),

deleted as (
    select caseid from {{ ref('stg_faers__deleted_cases') }}
)

select *
from reports
where caseid not in (select caseid from deleted)
qualify row_number() over (
    partition by caseid
    order by case_version desc nulls last,
             fda_received_date desc nulls last,
             try_cast(primaryid as bigint) desc
) = 1
