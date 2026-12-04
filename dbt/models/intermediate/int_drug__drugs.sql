-- The drug master: one row per ingredient set seen in any source, with a readable name.
-- key_type 'rxnorm': drug_key is RxNorm ingredient RxCUIs joined with '+'.
-- key_type 'local': an Indian product with no full RxNorm match (vaccines, blood products,
-- devices, partly matched combinations); drug_key is 'local:' plus its name, see
-- int_india__drug_name_map.

with keys as (
    select drug_key from {{ ref('int_drug__ndc_map') }}
    union
    select drug_key from {{ ref('int_faers__drug_name_map') }} where drug_key is not null
    union
    select drug_key from {{ ref('int_partd__drug_name_map') }} where drug_key is not null
    union
    select drug_key from {{ ref('int_india__drug_name_map') }} where match_method <> 'local_key'
),

ingredient_name_options as (
    -- current release first; then ingredients of discontinued products (RxNav history seed),
    -- then ingredients found for Indian names (RxNav name search seed)
    select rxcui as ingredient_rxcui, name, 1 as priority
    from {{ ref('stg_rxnorm__concepts') }} where term_type = 'IN'
    union all
    select ingredient_rxcui, ingredient_name, 2
    from {{ ref('rxnav_rxcui_ingredients') }} where nullif(ingredient_rxcui, '') is not null
    union all
    select ingredient_rxcui, ingredient_name, 3
    from {{ ref('rxnav_name_search') }} where nullif(ingredient_rxcui, '') is not null
),

ingredient_names as (
    -- one name per ingredient: the RxNav calls can spell it differently
    select ingredient_rxcui, name
    from ingredient_name_options
    qualify row_number() over (partition by ingredient_rxcui order by priority, name) = 1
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
    count(*)                                     as ingredient_count,
    'rxnorm'                                     as key_type
from ingredients
group by drug_key

union all

select
    drug_key,
    min(medicine)                                as drug_name,
    null                                         as ingredient_count,
    'local'                                      as key_type
from {{ ref('int_india__drug_name_map') }}
where match_method = 'local_key'
group by drug_key
