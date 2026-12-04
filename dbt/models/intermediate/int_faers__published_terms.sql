-- The side effect terms allowed in published files: the most reported terms, capped at
-- var('published_reaction_terms') (950). FAERS side effect names are MedDRA terms, and
-- MedDRA allows publications to use under 1,000 terms with its credit lines and without its
-- grouping or codes. Everything in serving/ uses only these terms; a test checks the total.

select reaction_term, count(*) as cases
from {{ ref('int_faers__case_reactions') }}
where caseid in (select caseid from {{ ref('int_faers__case_drugs') }})
group by 1
order by cases desc, reaction_term
limit {{ var('published_reaction_terms') }}
