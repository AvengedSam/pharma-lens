-- Names that point to ingredients: the ingredient itself, its salts (PIN), multi-ingredient
-- names (MIN) and brand names (BN). A brand or MIN can point to several ingredients.
-- match_name is the normalised form used for joining (see the normalise_name macro).

with concepts as (
    select rxcui, term_type, name from {{ ref('stg_rxnorm__concepts') }}
),

relationships as (
    select from_rxcui, relation, to_rxcui from {{ ref('stg_rxnorm__relationships') }}
),

name_to_ingredient as (
    select rxcui as named_rxcui, rxcui as ingredient_rxcui from concepts where term_type = 'IN'
    union all
    -- "IN has_form PIN"
    select r.to_rxcui, r.from_rxcui from relationships r where r.relation = 'has_form'
    union all
    -- "IN part_of MIN"
    select r.to_rxcui, r.from_rxcui from relationships r where r.relation = 'part_of'
    union all
    -- "IN has_tradename BN"
    select r.to_rxcui, r.from_rxcui from relationships r where r.relation = 'has_tradename'
)

select distinct
    {{ normalise_name('c.name') }} as match_name,
    c.term_type                     as name_type,
    n.ingredient_rxcui
from name_to_ingredient n
join concepts c on c.rxcui = n.named_rxcui and c.term_type in ('IN', 'PIN', 'MIN', 'BN')
join concepts i on i.rxcui = n.ingredient_rxcui and i.term_type = 'IN'
