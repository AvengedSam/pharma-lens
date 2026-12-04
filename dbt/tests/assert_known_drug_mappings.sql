-- Known answers, checked by hand against RxNav in week 1. Returns a row for each miss.
with expected (source, raw_value, drug_key) as (
    values
        ('ndc', '00093505698', '83367'),           -- atorvastatin 10 mg tablet
        ('faers_ai', 'ATORVASTATIN CALCIUM', '83367'),
        ('partd', 'Lipitor|Atorvastatin Calcium', '83367'),
        ('partd', 'Ozempic|Semaglutide', '1991302'),
        ('drug', 'atorvastatin', '83367')
),

actual as (
    select 'ndc' as source, ndc as raw_value, drug_key from {{ ref('int_drug__ndc_map') }}
    union all
    select 'faers_ai', active_ingredient_raw, drug_key
    from {{ ref('int_faers__drug_name_map') }}
    where match_method = 'active_ingredient'
    union all
    select 'partd', brand_name || '|' || generic_name, drug_key from {{ ref('int_partd__drug_name_map') }}
    union all
    select 'drug', lower(drug_name), drug_key from {{ ref('int_drug__drugs') }}
)

select e.*
from expected e
where not exists (
    select 1 from actual a
    where a.source = e.source and a.raw_value = e.raw_value and a.drug_key = e.drug_key
)
