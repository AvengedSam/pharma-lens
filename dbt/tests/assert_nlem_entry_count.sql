-- NLEM 2022 lists 459 numbered entries (384 distinct medicines; some sit in two sections,
-- and the pipeline keeps "Medicine (A)" style variants apart). Formulation numbers run 1..n
-- inside each entry.

with entries as (
    select section_no, medicine, count(*) as formulations, max(formulation_no) as max_formulation_no
    from {{ ref('stg_nlem__formulations') }}
    group by section_no, medicine
)

select 'entry count' as check_name, count(*) as found, 459 as expected
from entries
having count(*) <> 459

union all

select 'formulation numbering ' || section_no, formulations, max_formulation_no
from entries
where formulations <> max_formulation_no
