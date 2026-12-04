-- How much of each source maps to a drug. Shown on the Data quality page.

with medicaid as (
    select
        m.*,
        n.drug_key is not null as is_matched
    from {{ ref('stg_medicaid__utilization') }} m
    left join {{ ref('int_drug__ndc_map') }} n on n.ndc = m.ndc
    where not m.is_national_total
),

faers_primary as (
    select d.*, f.drug_key is not null as is_matched, f.match_method
    from {{ ref('stg_faers__drug_mentions') }} d
    join {{ ref('int_faers__cases') }} c on c.primaryid = d.primaryid
    left join {{ ref('int_faers__drug_name_map') }} f
      on f.active_ingredient_raw is not distinct from d.active_ingredient_raw
     and f.drug_name_raw is not distinct from d.drug_name_raw
    where d.role = 'PS'
)

select 'medicaid' as source, 'NDCs' as measure,
       count(distinct ndc) as total,
       count(distinct ndc) filter (where is_matched) as matched
from medicaid
union all
select 'medicaid', 'Rows', count(*), count(*) filter (where is_matched) from medicaid
union all
select 'medicaid', 'Reimbursed USD (unsuppressed rows)',
       sum(total_reimbursed_usd)::bigint,
       (sum(total_reimbursed_usd) filter (where is_matched))::bigint
from medicaid
union all
select 'faers', 'Primary suspect drug mentions', count(*), count(*) filter (where is_matched) from faers_primary
union all
select 'faers', 'Primary suspect, matched on active ingredient', count(*),
       count(*) filter (where match_method = 'active_ingredient') from faers_primary
union all
select 'faers', 'Primary suspect, matched on drug name (exact or stripped)', count(*),
       count(*) filter (where match_method in ('drug_name_exact', 'drug_name_stripped')) from faers_primary
