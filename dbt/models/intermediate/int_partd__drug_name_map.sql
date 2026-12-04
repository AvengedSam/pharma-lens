-- Each distinct (brand name, generic name) pair seen in any Part D file -> drug_key.
-- Part D has no NDC or RxCUI, only names. CMS shortens generic names to 30 characters
-- ("Levonorgestrel/Ethin.Estradiol"), so the brand name is the fallback. Order of trust:
--   1 generic_name: every '/' part of the generic name is an RxNorm ingredient or salt,
--                   or the whole generic name is an RxNorm name
--   2 brand_name:   the brand name is an RxNorm brand, ingredient, salt or combination
--   3 name_stripped: either name after removing strengths and dose forms (medium confidence)
-- Anything else stays unmatched and is counted in the match rate, never guessed.

with pairs as (
    select brand_name, generic_name from {{ ref('stg_partd__spending_by_drug') }}
    union
    select brand_name, generic_name from {{ ref('stg_partd__spending_quarterly') }}
    union
    select brand_name, generic_name from {{ ref('stg_partd__geography_by_drug') }}
),

lookup as (
    select match_name, name_type, try_cast(ingredient_rxcui as integer) as ingredient_rxcui
    from {{ ref('int_rxnorm__name_lookup') }}
),

generic_parts as (
    -- a trailing "/PF" means preservative free, not a second ingredient
    select distinct generic_name, {{ normalise_name('part') }} as part_name
    from (
        select generic_name,
               unnest(string_split(regexp_replace(generic_name, '/PF$', '', 'i'), '/')) as part
        from pairs
        where generic_name is not null
    )
    where trim(part) <> ''
),

generic_parts_match as (
    select
        p.generic_name,
        count(distinct p.part_name) as parts,
        count(distinct case when l.ingredient_rxcui is not null then p.part_name end) as matched_parts,
        list_sort(list_distinct(list(l.ingredient_rxcui) filter (where l.ingredient_rxcui is not null))) as ingredients
    from generic_parts p
    left join lookup l on l.match_name = p.part_name and l.name_type in ('IN', 'PIN')
    group by 1
),

names as (
    select distinct
        brand_name,
        generic_name,
        {{ normalise_name('generic_name') }} as generic_exact,
        {{ normalise_name('brand_name') }}   as brand_exact
    from pairs
),

names_stripped as (
    select *,
        {{ strip_dose_form('generic_exact') }} as generic_stripped,
        {{ strip_dose_form('brand_exact') }}   as brand_stripped
    from names
),

generic_whole as (
    select n.generic_name, list_sort(list_distinct(list(l.ingredient_rxcui))) as ingredients
    from (select distinct generic_name, generic_exact from names) n
    join lookup l on l.match_name = n.generic_exact
    group by 1
),

brand_exact as (
    select n.brand_name, list_sort(list_distinct(list(l.ingredient_rxcui))) as ingredients
    from (select distinct brand_name, brand_exact from names) n
    join lookup l on l.match_name = n.brand_exact
    group by 1
),

generic_stripped as (
    select n.generic_name, list_sort(list_distinct(list(l.ingredient_rxcui))) as ingredients
    from (select distinct generic_name, generic_exact, generic_stripped from names_stripped) n
    join lookup l on l.match_name = n.generic_stripped
    where n.generic_stripped <> n.generic_exact and n.generic_stripped <> ''
    group by 1
),

brand_stripped as (
    select n.brand_name, list_sort(list_distinct(list(l.ingredient_rxcui))) as ingredients
    from (select distinct brand_name, brand_exact, brand_stripped from names_stripped) n
    join lookup l on l.match_name = n.brand_stripped
    where n.brand_stripped <> n.brand_exact and n.brand_stripped <> ''
    group by 1
),

resolved as (
    select
        p.brand_name,
        p.generic_name,
        case
            when gp.parts > 0 and gp.parts = gp.matched_parts then gp.ingredients
            when gw.ingredients is not null then gw.ingredients
            when be.ingredients is not null then be.ingredients
            when gs.ingredients is not null then gs.ingredients
            when bs.ingredients is not null then bs.ingredients
        end as ingredients,
        case
            when gp.parts > 0 and gp.parts = gp.matched_parts then 'generic_name'
            when gw.ingredients is not null then 'generic_name'
            when be.ingredients is not null then 'brand_name'
            when gs.ingredients is not null or bs.ingredients is not null then 'name_stripped'
            else 'unmatched'
        end as match_method
    from pairs p
    left join generic_parts_match gp on gp.generic_name = p.generic_name
    left join generic_whole gw on gw.generic_name = p.generic_name
    left join brand_exact be on be.brand_name = p.brand_name
    left join generic_stripped gs on gs.generic_name = p.generic_name
    left join brand_stripped bs on bs.brand_name = p.brand_name
)

select
    brand_name,
    generic_name,
    array_to_string(ingredients, '+') as drug_key,
    match_method,
    case match_method
        when 'generic_name' then 'high'
        when 'brand_name' then 'high'
        when 'name_stripped' then 'medium'
    end as match_confidence
from resolved
