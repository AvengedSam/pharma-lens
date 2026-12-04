-- Each distinct (active ingredient, drug name) pair seen in FAERS -> drug_key.
-- Order of trust:
--   1 active_ingredient: every part of prod_ai (split on '\') is an RxNorm ingredient or salt
--   2 drug_name_exact:   the drug name is an RxNorm ingredient, salt, combination or brand
--   3 drug_name_stripped: the same after removing strengths and dose forms (medium confidence)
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

ingredient_parts as (
    select distinct active_ingredient_raw, {{ normalise_name('part') }} as part_name
    from (
        select active_ingredient_raw, unnest(string_split(active_ingredient_raw, '\')) as part
        from pairs
        where active_ingredient_raw is not null
    )
    where trim(part) <> ''
),

ingredient_match as (
    select
        p.active_ingredient_raw,
        count(distinct p.part_name) as parts,
        count(distinct case when l.ingredient_rxcui is not null then p.part_name end) as matched_parts,
        list_sort(list_distinct(list(l.ingredient_rxcui) filter (where l.ingredient_rxcui is not null))) as ingredients
    from ingredient_parts p
    left join lookup l on l.match_name = p.part_name and l.name_type in ('IN', 'PIN')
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
            when im.parts > 0 and im.parts = im.matched_parts then im.ingredients
            when ne.ingredients is not null then ne.ingredients
            when ns.ingredients is not null then ns.ingredients
        end as ingredients,
        case
            when im.parts > 0 and im.parts = im.matched_parts then 'active_ingredient'
            when ne.ingredients is not null then 'drug_name_exact'
            when ns.ingredients is not null then 'drug_name_stripped'
            else 'unmatched'
        end as match_method
    from pairs p
    left join ingredient_match im on im.active_ingredient_raw = p.active_ingredient_raw
    left join name_exact ne on ne.drug_name_raw = p.drug_name_raw
    left join name_stripped ns on ns.drug_name_raw = p.drug_name_raw
)

select
    active_ingredient_raw,
    drug_name_raw,
    mentions,
    array_to_string(ingredients, '+') as drug_key,
    match_method,
    case match_method
        when 'active_ingredient' then 'high'
        when 'drug_name_exact' then 'high'
        when 'drug_name_stripped' then 'medium'
    end as match_confidence
from resolved
