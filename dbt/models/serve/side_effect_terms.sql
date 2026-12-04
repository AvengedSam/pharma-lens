{{ config(location=var('serving_dir') ~ '/side_effect_terms.parquet') }}
-- The published side effect terms: cases reporting each (the PRR denominator) and how many
-- drugs it is flagged for.

select
    t.reaction_term,
    max(f.reaction_cases)                        as cases,
    count(*) filter (where f.is_signal)          as flagged_drugs
from {{ ref('int_faers__published_terms') }} t
join {{ ref('fct_faers_drug_reactions') }} f using (reaction_term)
group by 1
order by 2 desc, 1
