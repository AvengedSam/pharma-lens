-- Each NLEM and NPPA medicine name -> drug_key.
-- Indian lists use British and INN names (paracetamol, adrenaline, lignocaine) and write
-- combinations as "Lignocaine (A) + Adrenaline (B)". `ingest rxnav-names` splits every name into
-- ingredient parts and the spellings to try for each (seed india_name_parts), and caches RxNav's
-- answer for each spelling (seed rxnav_name_search). For each part the first spelling that
-- resolves wins:
--   rxnorm_release  an ingredient, salt or combination name in the local RxNorm file
--   rxnav_search    RxNav finds the exact name in any vocabulary of the full RxNorm release
--                   (British and INN names, medicines not sold in the US), and every concept
--                   it finds has the same ingredients
-- A name maps only when every part does. Anything else (vaccines, blood products, devices,
-- partly matched combinations) gets a local key, 'local:' plus the name without spaces or
-- (A)/(B) labels, so NLEM and NPPA rows for the same product still meet. Nothing is guessed.

with names as (
    select distinct medicine from {{ ref('stg_nlem__formulations') }}
    union
    select distinct medicine from {{ ref('stg_nppa__ceiling_prices') }}
),

parts as (
    select medicine, part_no, candidate_no, candidate from {{ ref('india_name_parts') }}
),

lookup as (
    select match_name, try_cast(ingredient_rxcui as integer) as ingredient_rxcui
    from {{ ref('int_rxnorm__name_lookup') }}
    where name_type in ('IN', 'PIN', 'MIN')
),

local_answer as (
    select c.candidate, list_sort(list_distinct(list(l.ingredient_rxcui))) as ingredients
    from (select distinct candidate from parts) c
    join lookup l on l.match_name = {{ normalise_name('c.candidate') }}
    group by 1
),

rxnav_concepts as (
    select candidate, rxcui, list_sort(list_distinct(list(try_cast(ingredient_rxcui as integer)))) as ingredients
    from {{ ref('rxnav_name_search') }}
    where nullif(ingredient_rxcui, '') is not null
    group by 1, 2
),

rxnav_answer as (
    -- only when every concept RxNav found for the name has the same ingredients
    select candidate, any_value(ingredients) as ingredients
    from rxnav_concepts
    group by 1
    having count(distinct ingredients) = 1
),

part_options as (
    select
        p.medicine, p.part_no, p.candidate_no, p.candidate,
        coalesce(la.ingredients, ra.ingredients) as ingredients,
        case when la.ingredients is not null then 'rxnorm_release' else 'rxnav_search' end as method
    from parts p
    left join local_answer la on la.candidate = p.candidate
    left join rxnav_answer ra on ra.candidate = p.candidate
),

part_resolved as (
    select * from part_options
    where ingredients is not null
    qualify row_number() over (partition by medicine, part_no order by candidate_no) = 1
),

part_counts as (
    select medicine, count(distinct part_no) as parts from parts group by 1
),

name_resolved as (
    select
        medicine,
        list_sort(list_distinct(flatten(list(ingredients)))) as ingredients,
        count(*)                                             as resolved_parts,
        bool_or(method = 'rxnav_search')                     as used_rxnav,
        string_agg(candidate, ' + ' order by part_no)        as matched_as
    from part_resolved
    group by 1
),

outside_rxnorm as (
    -- RxCUIs that RxNav knows only from other vocabularies, with no RxNorm ingredient
    select p.medicine, string_agg(distinct s.rxcui, ',' order by s.rxcui) as rxcuis
    from parts p
    join {{ ref('rxnav_name_search') }} s on s.candidate = p.candidate
    where nullif(s.rxcui, '') is not null and nullif(s.ingredient_rxcui, '') is null
    group by 1
),

mapped as (
    select
        n.medicine,
        coalesce(nr.resolved_parts = pc.parts, false) as is_matched,
        nr.ingredients,
        nr.used_rxnav,
        nr.matched_as,
        pc.parts,
        o.rxcuis as outside_rxcuis
    from names n
    left join part_counts pc on pc.medicine = n.medicine
    left join name_resolved nr on nr.medicine = n.medicine
    left join outside_rxnorm o on o.medicine = n.medicine
)

select
    medicine,
    case
        when is_matched then array_to_string(ingredients, '+')
        else 'local:' || replace({{ normalise_name("regexp_replace(medicine, '\\(\\s*[A-Ca-c]\\s*\\)', ' ', 'g')") }}, ' ', '')
    end                                                         as drug_key,
    case
        when not is_matched then 'local_key'
        when used_rxnav then 'rxnav_search'
        else 'rxnorm_release'
    end                                                         as match_method,
    case when is_matched then 'high' end                        as match_confidence,
    case when is_matched then matched_as end                    as matched_as,
    parts                                                       as ingredient_parts,
    case when not is_matched then outside_rxcuis end            as rxcui_outside_rxnorm
from mapped
