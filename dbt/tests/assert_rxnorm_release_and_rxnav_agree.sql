-- Where a spelling of an Indian name is found both in the local RxNorm file and by RxNav's
-- name search, both must give the same ingredients. This checks the RxNav route on the names
-- the local file can confirm.

with local_answer as (
    select p.candidate, list_sort(list_distinct(list(try_cast(l.ingredient_rxcui as integer)))) as ingredients
    from (select distinct candidate from {{ ref('india_name_parts') }}) p
    join {{ ref('int_rxnorm__name_lookup') }} l
      on l.match_name = {{ normalise_name('p.candidate') }}
     and l.name_type in ('IN', 'PIN', 'MIN')
    group by 1
),

rxnav_answer as (
    select candidate, list_sort(list_distinct(list(try_cast(ingredient_rxcui as integer)))) as ingredients
    from {{ ref('rxnav_name_search') }}
    where nullif(ingredient_rxcui, '') is not null
    group by 1
)

select l.candidate, l.ingredients as release_ingredients, r.ingredients as rxnav_ingredients
from local_answer l
join rxnav_answer r using (candidate)
where l.ingredients <> r.ingredients
