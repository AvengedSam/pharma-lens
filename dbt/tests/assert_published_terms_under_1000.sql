-- MedDRA allows a publication to show under 1,000 distinct terms in total. Fails if the
-- published files hold 1,000 or more distinct side effect terms between them.

with published as (
    select reaction_term from {{ ref('side_effects') }}
    union
    select reaction_term from {{ ref('side_effect_terms') }}
)

select count(*) as distinct_terms
from published
having count(*) >= 1000
