{{ config(location=var('serving_dir') ~ '/side_effects.parquet') }}
-- Side effects reported with each suspect drug in at least 3 cases, published terms only
-- (see int_faers__published_terms), with PRR, chi-square and the signal flag.

select f.drug_key, f.reaction_term, f.cases, f.prr, f.chi_square, f.is_signal
from {{ ref('fct_faers_drug_reactions') }} f
join {{ ref('int_faers__published_terms') }} t using (reaction_term)
order by f.drug_key, f.cases desc, f.reaction_term
