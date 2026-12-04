-- Cases FDA removed. Any version of these cases is dropped.

select distinct trim(caseid) as caseid
from {{ source('lake', 'faers_deleted') }}
where regexp_full_match(trim(caseid), '\d+')
