-- Each distinct (active ingredient, drug name) pair seen in FAERS -> drug_key.
-- Order of trust:
--   1 active_ingredient:       every part of prod_ai (split on '\') is an RxNorm ingredient or
--                              salt in the local file
--   2 active_ingredient_rxnav: every part is found there or by RxNav's name search, which knows
--                              salts, withdrawn and non-US medicines (see int_rxnav__name_answers)
--   3 drug_name_exact:         the drug name is an RxNorm ingredient, salt, combination or brand
--   4 drug_name_rxnav:         RxNav finds the drug name
--   5 drug_name_stripped:      the drug name after removing strengths and dose forms (medium)
-- Anything else stays unmatched and is counted in the match rate, never guessed.

with pairs as (
    select active_ingredient_raw, drug_name_raw, count(*) as mentions
    from {{ ref('stg_faers__drug_mentions') }}
    group by all
),

lookup as (
    select match_name, name_type, try_cast(ingredient_rxcui as integer) as ingredient_rxcui
    from {{ ref('int_rxnorm__name_lookup') }}
),

rxnav as (
    select match_name, ingredients from {{ ref('int_rxnav__name_answers') }}
),

ingredient_parts as (
    select distinct active_ingredient_raw, {{ normalise_name('part') }} as part_name
    from (
        select active_ingredient_raw, unnest(string_split(active_ingredient_raw, '\')) as part
        from pairs
        where active_ingredient_raw is not null
    )
    where trim(part) <> ''
),

part_answers as (
    select
        p.active_ingredient_raw,
        p.part_name,
        list_sort(list_distinct(list(l.ingredient_rxcui) filter (where l.ingredient_rxcui is not null))) as local_ingredients
    from ingredient_parts p
    left join lookup l on l.match_name = p.part_name and l.name_type in ('IN', 'PIN')
    group by 1, 2
),

ingredient_match as (
    select
        a.active_ingredient_raw,
        count(*) as parts,
        count(*) filter (where len(a.local_ingredients) > 0) as local_parts,
        count(*) filter (where len(a.local_ingredients) > 0 or r.ingredients is not null) as resolved_parts,
        list_sort(list_distinct(flatten(list(a.local_ingredients)))) as local_set,
        list_sort(list_distinct(flatten(list(
            case when len(a.local_ingredients) > 0 then a.local_ingredients else r.ingredients end
        )))) as resolved_set
    from part_answers a
    left join rxnav r on r.match_name = a.part_name
    group by 1
),

names as (
    select distinct
        drug_name_raw,
        {{ normalise_name('drug_name_raw') }} as exact_name
    from pairs
    where drug_name_raw is not null
),

names_stripped as (
    select drug_name_raw, exact_name, {{ strip_dose_form('exact_name') }} as stripped_name
    from names
),

name_exact as (
    select n.drug_name_raw, list_sort(list_distinct(list(l.ingredient_rxcui))) as ingredients
    from names_stripped n
    join lookup l on l.match_name = n.exact_name
    group by 1
),

name_rxnav as (
    select n.drug_name_raw, r.ingredients
    from names_stripped n
    join rxnav r on r.match_name = n.exact_name
),

name_stripped as (
    select n.drug_name_raw, list_sort(list_distinct(list(l.ingredient_rxcui))) as ingredients
    from names_stripped n
    join lookup l on l.match_name = n.stripped_name
    where n.stripped_name <> n.exact_name and n.stripped_name <> ''
    group by 1
),

resolved as (
    select
        p.active_ingredient_raw,
        p.drug_name_raw,
        p.mentions,
        case
            when im.parts > 0 and im.parts = im.local_parts then im.local_set
            when im.parts > 0 and im.parts = im.resolved_parts then im.resolved_set
            when ne.ingredients is not null then ne.ingredients
            when nr.ingredients is not null then nr.ingredients
            when ns.ingredients is not null then ns.ingredients
        end as ingredients,
        case
            when im.parts > 0 and im.parts = im.local_parts then 'active_ingredient'
            when im.parts > 0 and im.parts = im.resolved_parts then 'active_ingredient_rxnav'
            when ne.ingredients is not null then 'drug_name_exact'
            when nr.ingredients is not null then 'drug_name_rxnav'
            when ns.ingredients is not null then 'drug_name_stripped'
            else 'unmatched'
        end as match_method
    from pairs p
    left join ingredient_match im on im.active_ingredient_raw = p.active_ingredient_raw
    left join name_exact ne on ne.drug_name_raw = p.drug_name_raw
    left join name_rxnav nr on nr.drug_name_raw = p.drug_name_raw
    left join name_stripped ns on ns.drug_name_raw = p.drug_name_raw
)

select
    active_ingredient_raw,
    drug_name_raw,
    mentions,
    array_to_string(ingredients, '+') as drug_key,
    match_method,
    case
        when match_method in ('active_ingredient', 'active_ingredient_rxnav', 'drug_name_exact', 'drug_name_rxnav') then 'high'
        when match_method = 'drug_name_stripped' then 'medium'
    end as match_confidence
from resolved
