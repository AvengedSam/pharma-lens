-- One row per FAERS case and reported side effect, on the latest version of each case.
-- FDA spells a few terms in more than one case ("Off label use" / "Off Label Use"), so terms
-- are compared in lower case and shown in their most common spelling.

with reactions as (
    select c.caseid, trim(r.reaction_term) as reaction_term
    from {{ ref('int_faers__cases') }} c
    join {{ ref('stg_faers__reactions') }} r on r.primaryid = c.primaryid
    where nullif(trim(r.reaction_term), '') is not null
),

spelling_counts as (
    select lower(reaction_term) as term_key, reaction_term, count(*) as mentions
    from reactions
    group by 1, 2
),

spellings as (
    select term_key, reaction_term
    from spelling_counts
    qualify row_number() over (partition by term_key order by mentions desc, reaction_term) = 1
)

select distinct r.caseid, s.reaction_term
from reactions r
join spellings s on s.term_key = lower(r.reaction_term)
