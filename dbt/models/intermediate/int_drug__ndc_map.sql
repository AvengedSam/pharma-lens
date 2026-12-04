-- NDC -> drug (its set of active ingredients). drug_key is the ingredient RxCUIs, sorted and
-- joined with '+', so atorvastatin is '83367' and amlodipine with atorvastatin is '17767+83367'.
-- First the current RxNorm release; then, for NDCs it no longer lists (discontinued
-- products), RxNav's NDC history from the cached seeds.

with current_release as (
    select n.ndc, try_cast(p.ingredient_rxcui as integer) as ingredient_rxcui
    from {{ ref('stg_rxnorm__ndcs') }} n
    join {{ ref('int_rxnorm__product_ingredients') }} p on p.product_rxcui = n.product_rxcui
),

history as (
    select s.ndc, try_cast(i.ingredient_rxcui as integer) as ingredient_rxcui
    from {{ ref('rxnav_ndc_status') }} s
    join {{ ref('rxnav_rxcui_ingredients') }} i on i.rxcui = s.rxcui
    where nullif(i.ingredient_rxcui, '') is not null
      and s.ndc not in (select ndc from current_release)
),

combined as (
    select ndc, ingredient_rxcui, 'rxnorm_ndc' as match_method from current_release
    union all
    select ndc, ingredient_rxcui, 'rxnav_ndc_history' from history
)

select
    ndc,
    array_to_string(list_sort(list_distinct(list(ingredient_rxcui))), '+') as drug_key,
    count(distinct ingredient_rxcui)                                        as ingredient_count,
    any_value(match_method)                                                 as match_method,
    'high'                                                                  as match_confidence
from combined
group by ndc
