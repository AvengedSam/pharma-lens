-- The drug master: one row per ingredient set seen in any source, with a readable name.

with keys as (
    select drug_key from {{ ref('int_drug__ndc_map') }}
    union
    select drug_key from {{ ref('int_faers__drug_name_map') }} where drug_key is not null
    union
    select drug_key from {{ ref('int_partd__drug_name_map') }} where drug_key is not null
),

ingredient_names as (
    -- current release first; ingredients of discontinued products come from the RxNav seed
    select rxcui as ingredient_rxcui, name from {{ ref('stg_rxnorm__concepts') }} where term_type = 'IN'
    union all
    -- one name per ingredient: the relations and history calls can spell it differently
    select ingredient_rxcui, min(ingredient_name)
    from {{ ref('rxnav_rxcui_ingredients') }}
    where nullif(ingredient_rxcui, '') is not null
      and ingredient_rxcui not in (
          select rxcui from {{ ref('stg_rxnorm__concepts') }} where term_type = 'IN'
      )
    group by ingredient_rxcui
),

ingredients as (
    select k.drug_key, i.ingredient_rxcui, n.name
    from keys k,
         unnest(string_split(k.drug_key, '+')) as i(ingredient_rxcui)
    join ingredient_names n on n.ingredient_rxcui = i.ingredient_rxcui
)

select
    drug_key,
    array_to_string(list_sort(list(name)), ' / ') as drug_name,
    count(*)                                     as ingredient_count
from ingredients
group by drug_key
