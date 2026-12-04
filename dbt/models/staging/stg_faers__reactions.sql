-- One row per reaction term (MedDRA preferred term) on a report.

select
    trim(primaryid)        as primaryid,
    trim(caseid)           as caseid,
    trim(pt)               as reaction_term,
    _quarter               as source_quarter
from {{ source('lake', 'faers_reac') }}
where primaryid is not null and nullif(trim(pt), '') is not null
