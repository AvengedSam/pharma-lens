-- Names the local RxNorm file can't match exactly, for `python -m pharma_lens ingest rxnav-names`
-- to send to RxNav. That step skips names already in the seed, so after a new source period
-- the order is: dbt build, ingest rxnav-names, dbt build.
--   FAERS:  active ingredient parts and drug names of pairs seen at least 3 times as a
--           primary or secondary suspect drug (rarer pairs barely move the match rate)
--   Part D: generic names, their '/' parts, brand names, and brand names without device names
--           (supplies such as pen needles are not drugs and are not looked up)
-- Indian names are split and looked up by the Python step itself (seed india_name_parts).

with faers_suspect as (
    select active_ingredient_raw, drug_name_raw
    from {{ ref('stg_faers__drug_mentions') }}
    where role in ('PS', 'SS')
    group by all
    having count(*) >= 3
),

faers_open as (
    select f.active_ingredient_raw, f.drug_name_raw
    from faers_suspect f
    join {{ ref('int_faers__drug_name_map') }} m
      on m.active_ingredient_raw is not distinct from f.active_ingredient_raw
     and m.drug_name_raw is not distinct from f.drug_name_raw
    where m.match_method not in ('active_ingredient', 'drug_name_exact')
),

partd_open as (
    select brand_name, generic_name
    from {{ ref('int_partd__drug_name_map') }}
    where match_method not in ('generic_name', 'brand_name', 'brand_name_device', 'supply')
),

names as (
    select 'faers' as source, unnest(string_split(active_ingredient_raw, '\')) as name
    from faers_open where active_ingredient_raw is not null
    union all
    select 'faers', drug_name_raw from faers_open where drug_name_raw is not null
    union all
    select 'partd', generic_name from partd_open where generic_name is not null
    union all
    select 'partd', unnest(string_split(regexp_replace(generic_name, '/PF$', '', 'i'), '/'))
    from partd_open where generic_name is not null
    union all
    select 'partd', brand_name from partd_open where brand_name is not null
    union all
    select 'partd', {{ strip_device_words(normalise_name('brand_name')) }}
    from partd_open where brand_name is not null
)

select
    lower(trim(name))                                  as candidate,
    string_agg(distinct source, ',' order by source)   as sources
from names
where trim(name) <> ''
group by 1
