-- Names a person might search for, each pointing at one drug: the RxNorm name, US brand and
-- generic names from Part D, and Indian names from NLEM and NPPA. A name that points at
-- more than one drug (a brand sold as two strengths of different combinations) keeps all.

with names as (
    select drug_key, drug_name as alias, 'RxNorm name' as alias_type from {{ ref('int_drug__drugs') }}
    union
    select drug_key, brand_name, 'US brand' from {{ ref('fct_partd_spend') }}
    union
    select drug_key, generic_name, 'US generic name' from {{ ref('fct_partd_spend') }}
    union
    select drug_key, medicine, 'Indian name' from {{ ref('int_india__drug_name_map') }}
)

select distinct
    drug_key,
    trim(regexp_replace(alias, '\*$', '')) as alias,
    alias_type
from names
where nullif(trim(alias), '') is not null
