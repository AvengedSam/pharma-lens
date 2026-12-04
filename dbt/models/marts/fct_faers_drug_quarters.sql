-- FAERS cases per suspect drug and quarter, by the date FDA first received the case.
-- Only quarters the loaded files cover: a case first received earlier but updated later
-- shows up in a loaded file with an old date, and would make early quarters look sparse.

with cases as (
    select caseid, coalesce(fda_initial_date, fda_received_date) as first_received
    from {{ ref('int_faers__cases') }}
),

first_loaded_quarter as (
    select min(make_date(left(source_quarter, 4)::integer,
                         (right(source_quarter, 1)::integer - 1) * 3 + 1, 1)) as quarter_start
    from {{ ref('stg_faers__reports') }}
)

select
    d.drug_key,
    date_trunc('quarter', c.first_received)::date as quarter_start,
    count(*)                                      as cases
from {{ ref('int_faers__case_drugs') }} d
join cases c using (caseid)
where c.first_received >= (select quarter_start from first_loaded_quarter)
group by 1, 2
