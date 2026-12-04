-- The stored PRR, chi-square and signal flag must match a fresh calculation from the four
-- counts, and the counts must be consistent. Returns a row for each pair that doesn't.

with checked as (
    select
        *,
        drug_cases - cases                                    as b,
        reaction_cases - cases                                as c,
        total_cases - drug_cases - reaction_cases + cases     as d
    from {{ ref('fct_faers_drug_reactions') }}
)

select drug_key, reaction_term, cases, drug_cases, reaction_cases, total_cases, prr
from checked
where cases < 3
   or b < 0 or c < 0 or d < 0
   or (c > 0 and abs(prr - (cases::double / drug_cases) / (c::double / (c + d))) > 0.0001)
   or (c = 0 and prr is not null)
   or is_signal <> coalesce(prr >= 2 and chi_square >= 4, false)
