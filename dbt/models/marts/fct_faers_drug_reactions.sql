-- Side effect counts and disproportionality for each suspect drug and side effect reported
-- together in at least 3 FAERS cases (all terms; serving/ keeps only the published ones).
--
-- Counted over cases with at least one matched suspect drug and at least one side effect:
--   a  cases with the drug and the side effect      (cases)
--   b  cases with the drug, without the side effect  (drug_cases - a)
--   c  cases with the side effect, without the drug  (reaction_cases - a)
--   d  cases with neither                            (total_cases - a - b - c)
-- PRR (proportional reporting ratio) = (a / (a + b)) / (c / (c + d))
-- Chi-square with Yates' correction = N (|ad - bc| - N/2)^2 / ((a+b)(c+d)(a+c)(b+d))
-- Signal (Evans 2001): PRR at least 2, chi-square at least 4, at least 3 cases.
-- A signal means the side effect is reported unusually often with the drug. It doesn't
-- prove the drug caused it.

with case_drugs as (
    select * from {{ ref('int_faers__case_drugs') }}
),

case_reactions as (
    select * from {{ ref('int_faers__case_reactions') }}
),

cases as (
    select caseid from case_drugs
    intersect
    select caseid from case_reactions
),

total as (
    select count(*)::double as total_cases from cases
),

drug_totals as (
    select drug_key, count(*)::double as drug_cases
    from case_drugs where caseid in (select caseid from cases)
    group by 1
),

reaction_totals as (
    select reaction_term, count(*)::double as reaction_cases
    from case_reactions where caseid in (select caseid from cases)
    group by 1
),

pairs as (
    select d.drug_key, r.reaction_term, count(*)::double as a
    from case_drugs d
    join case_reactions r using (caseid)
    group by 1, 2
    having count(*) >= 3
),

cells as (
    select
        p.drug_key,
        p.reaction_term,
        p.a,
        dt.drug_cases - p.a                                         as b,
        rt.reaction_cases - p.a                                     as c,
        t.total_cases - dt.drug_cases - rt.reaction_cases + p.a     as d,
        dt.drug_cases,
        rt.reaction_cases,
        t.total_cases
    from pairs p
    join drug_totals dt using (drug_key)
    join reaction_totals rt using (reaction_term)
    cross join total t
),

measures as (
    -- rounded before the signal rule, so the flag always agrees with the published numbers
    select
        *,
        round(case when c > 0 then (a / (a + b)) / (c / (c + d)) end, 4) as prr,
        round(total_cases * power(greatest(abs(a * d - b * c) - total_cases / 2, 0), 2)
            / ((a + b) * (c + d) * (a + c) * (b + d)), 4)              as chi_square
    from cells
)

select
    drug_key,
    reaction_term,
    a::bigint                                                    as cases,
    drug_cases::bigint                                           as drug_cases,
    reaction_cases::bigint                                       as reaction_cases,
    total_cases::bigint                                          as total_cases,
    prr,
    chi_square,
    coalesce(prr >= 2 and chi_square >= 4 and a >= 3, false)     as is_signal
from measures
