-- Each yearly Medicaid file must only hold rows for its own year.
select _file_year, _year, count(*) as row_count
from {{ source('lake', 'medicaid_sdud') }}
where try_cast(_year as integer) is distinct from try_cast(_file_year as integer)
group by all
