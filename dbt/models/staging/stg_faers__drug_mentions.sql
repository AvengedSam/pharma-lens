-- One row per drug listed on a report. role: PS primary suspect, SS secondary suspect,
-- C concomitant, I interacting, DN not administered.

select
    trim(primaryid)                    as primaryid,
    trim(caseid)                       as caseid,
    try_cast(drug_seq as integer)      as drug_seq,
    upper(trim(role_cod))              as role,
    nullif(trim(drugname), '')         as drug_name_raw,
    nullif(trim(prod_ai), '')          as active_ingredient_raw,
    upper(trim(route))                 as route,
    _quarter                           as source_quarter
from {{ source('lake', 'faers_drug') }}
where primaryid is not null
