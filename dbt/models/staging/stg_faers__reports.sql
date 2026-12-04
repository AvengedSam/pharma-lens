-- One row per FAERS report version (primaryid). A case (caseid) can have several versions
-- across quarters; int_faers__cases keeps the latest one.

select
    trim(primaryid)                          as primaryid,
    trim(caseid)                             as caseid,
    try_cast(caseversion as integer)         as case_version,
    upper(trim(i_f_code))                    as initial_or_followup,
    try_strptime(trim(fda_dt), '%Y%m%d')::date      as fda_received_date,
    try_strptime(trim(init_fda_dt), '%Y%m%d')::date as fda_initial_date,
    trim(event_dt)                           as event_date_text,
    upper(trim(rept_cod))                    as report_type,
    try_cast(age as double)                  as age,
    upper(trim(age_cod))                     as age_unit,
    upper(trim(sex))                         as sex,
    upper(trim(occp_cod))                    as reporter_type,
    upper(trim(occr_country))                as occurrence_country,
    _quarter                                 as source_quarter
from {{ source('lake', 'faers_demo') }}
where primaryid is not null
