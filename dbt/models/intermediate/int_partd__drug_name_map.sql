-- Each distinct (brand name, generic name) pair seen in any Part D file -> drug_key.
-- Part D has no NDC or RxCUI, only names. CMS shortens generic names to 30 characters
-- ("Levonorgestrel/Ethin.Estradiol"), so the brand name is the fallback.
-- Pen needles, syringes, insulin pump pods and the like are supplies, not drugs (seed
-- partd_supplies): match_method 'supply', no drug_key, left out of the drug match rate.
-- For drugs, the order of trust (generic name parts are resolved in int_partd__generic_parts):
--   1 generic_name:          every part of the generic name is an RxNorm ingredient or salt in
--                            the local file, or the whole generic name is an RxNorm name
--   2 generic_name_rxnav:    the same, with names also found by RxNav's name search
--                            (see int_rxnav__name_answers)
--   3 brand_name:            the brand name is an RxNorm brand, ingredient, salt or combination
--   4 brand_name_device:     the same after removing device names ("Trelegy Ellipta" is the
--                            brand "Trelegy", "Basaglar Kwikpen U-100" is "Basaglar")
--   5 brand_name_rxnav:      RxNav finds the brand name, as written or without device names
--   6 generic_name_expanded: every part resolves once CMS abbreviations are spelled out and
--                            cut-off words completed (medium confidence)
--   7 name_stripped:         either name after removing strengths, dose forms and device names
--                            (medium confidence)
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

rxnav as (
    select match_name, ingredients from {{ ref('int_rxnav__name_answers') }}
),

supplies as (
    select distinct p.generic_name
    from (select distinct generic_name from pairs where generic_name is not null) p
    join {{ ref('partd_supplies') }} s on starts_with(lower(p.generic_name), s.generic_name_prefix)
),

generic_parts_match as (
    -- each part's ingredients come from the first way it resolved (local, rxnav, completed)
    select
        generic_name,
        count(*) filter (where resolved_by is distinct from 'dropped')              as parts,
        count(*) filter (where resolved_by = 'local')                               as local_parts,
        count(*) filter (where resolved_by in ('local', 'rxnav'))                   as rxnav_parts,
        count(*) filter (where resolved_by is not null)                             as resolved_parts,
        count(*)                                                                    as all_parts,
        list_sort(list_distinct(flatten(list(ingredients) filter (where ingredients is not null)))) as ingredients
    from {{ ref('int_partd__generic_parts') }}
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
        {{ strip_device_words('brand_exact') }}                         as brand_device,
        {{ strip_dose_form('generic_exact') }}                          as generic_stripped,
        {{ strip_dose_form(strip_device_words('brand_exact')) }}        as brand_stripped
    from names
),

generic_whole as (
    select n.generic_name, list_sort(list_distinct(list(l.ingredient_rxcui))) as ingredients
    from (select distinct generic_name, generic_exact from names) n
    join lookup l on l.match_name = n.generic_exact
    group by 1
),

generic_whole_rxnav as (
    select distinct n.generic_name, r.ingredients
    from (select distinct generic_name, generic_exact from names) n
    join rxnav r on r.match_name = n.generic_exact
),

brand_exact as (
    select n.brand_name, list_sort(list_distinct(list(l.ingredient_rxcui))) as ingredients
    from (select distinct brand_name, brand_exact from names) n
    join lookup l on l.match_name = n.brand_exact
    group by 1
),

brand_device as (
    select n.brand_name, list_sort(list_distinct(list(l.ingredient_rxcui))) as ingredients
    from (select distinct brand_name, brand_exact, brand_device from names_stripped) n
    join lookup l on l.match_name = n.brand_device
    where n.brand_device <> n.brand_exact and n.brand_device <> ''
    group by 1
),

brand_rxnav as (
    -- the brand as written first, then without device names
    select brand_name, arg_min(ingredients, preference) as ingredients
    from (
        select n.brand_name, r.ingredients, 1 as preference
        from (select distinct brand_name, brand_exact from names) n
        join rxnav r on r.match_name = n.brand_exact
        union all
        select n.brand_name, r.ingredients, 2
        from (select distinct brand_name, brand_device from names_stripped) n
        join rxnav r on r.match_name = n.brand_device
    )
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
            when su.generic_name is not null then null
            when gp.local_parts = gp.all_parts then gp.ingredients
            when gw.ingredients is not null then gw.ingredients
            when gp.rxnav_parts = gp.all_parts then gp.ingredients
            when gr.ingredients is not null then gr.ingredients
            when be.ingredients is not null then be.ingredients
            when bd.ingredients is not null then bd.ingredients
            when br.ingredients is not null then br.ingredients
            when gp.parts > 0 and gp.resolved_parts = gp.all_parts then gp.ingredients
            when gs.ingredients is not null then gs.ingredients
            when bs.ingredients is not null then bs.ingredients
        end as ingredients,
        case
            when su.generic_name is not null then 'supply'
            when gp.local_parts = gp.all_parts then 'generic_name'
            when gw.ingredients is not null then 'generic_name'
            when gp.rxnav_parts = gp.all_parts then 'generic_name_rxnav'
            when gr.ingredients is not null then 'generic_name_rxnav'
            when be.ingredients is not null then 'brand_name'
            when bd.ingredients is not null then 'brand_name_device'
            when br.ingredients is not null then 'brand_name_rxnav'
            when gp.parts > 0 and gp.resolved_parts = gp.all_parts then 'generic_name_expanded'
            when gs.ingredients is not null or bs.ingredients is not null then 'name_stripped'
            else 'unmatched'
        end as match_method
    from pairs p
    left join supplies su on su.generic_name = p.generic_name
    left join generic_parts_match gp on gp.generic_name = p.generic_name
    left join generic_whole gw on gw.generic_name = p.generic_name
    left join generic_whole_rxnav gr on gr.generic_name = p.generic_name
    left join brand_exact be on be.brand_name = p.brand_name
    left join brand_device bd on bd.brand_name = p.brand_name
    left join brand_rxnav br on br.brand_name = p.brand_name
    left join generic_stripped gs on gs.generic_name = p.generic_name
    left join brand_stripped bs on bs.brand_name = p.brand_name
)

select
    brand_name,
    generic_name,
    array_to_string(ingredients, '+') as drug_key,
    match_method,
    case
        when match_method in ('generic_name_expanded', 'name_stripped') then 'medium'
        when match_method not in ('supply', 'unmatched') then 'high'
    end as match_confidence,
    case when match_method = 'supply' then 'supply' else 'drug' end as item_type
from resolved
