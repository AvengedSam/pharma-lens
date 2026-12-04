-- RxNav's answer for every name it was asked about (seed rxnav_name_search, written by
-- `python -m pharma_lens ingest rxnav-names`), one row per normalised name.
-- RxNav searches every vocabulary in the full RxNorm release, so it knows names the local
-- prescribable file lacks: British and INN names, withdrawn and non-US medicines, salts.
-- A name resolves only when every RxNorm concept RxNav found for it has the same ingredients.
-- Names RxNav knows only from other vocabularies, or not at all, are left out.
-- Food names in FAERS (beef, corn, clam) find only the allergen extracts used in skin tests,
-- which are a different product, so an allergen extract answer counts only when the name
-- itself says extract or allergen.

with concepts as (
    select
        {{ normalise_name('candidate') }} as match_name,
        rxcui,
        list_sort(list_distinct(list(try_cast(ingredient_rxcui as integer)))) as ingredients,
        bool_or(lower(ingredient_name) like '%allergenic extract%')            as is_allergen_extract
    from {{ ref('rxnav_name_search') }}
    where nullif(ingredient_rxcui, '') is not null
    group by 1, 2
)

select match_name, any_value(ingredients) as ingredients
from concepts
group by 1
having count(distinct ingredients) = 1
   and (not bool_or(is_allergen_extract) or regexp_matches(match_name, '\b(extract|allergen|allergenic)\b'))
