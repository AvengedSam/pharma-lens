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
),

partd_all as (
    -- 'Overall' rows only: the per-manufacturer rows repeat the same spend
    select s.*, p.drug_key is not null as is_matched, p.match_method, coalesce(p.item_type = 'supply', false) as is_supply
    from {{ ref('stg_partd__spending_by_drug') }} s
    left join {{ ref('int_partd__drug_name_map') }} p
      on p.brand_name = s.brand_name and p.generic_name = s.generic_name
    where s.is_overall
),

partd_annual as (
    -- drugs only: supplies (pen needles, syringes, pump pods) are not expected to match
    select * from partd_all where not is_supply
),

india_names as (
    select medicine, match_method, match_method <> 'local_key' as is_matched
    from {{ ref('int_india__drug_name_map') }}
),

nlem as (
    select f.*, n.is_matched, n.match_method
    from {{ ref('stg_nlem__formulations') }} f
    join india_names n using (medicine)
),

nppa as (
    select p.*, n.is_matched, n.match_method
    from {{ ref('stg_nppa__ceiling_prices') }} p
    join india_names n using (medicine)
),

partd_state as (
    select g.*, p.drug_key is not null as is_matched
    from {{ ref('stg_partd__geography_by_drug') }} g
    left join {{ ref('int_partd__drug_name_map') }} p
      on p.brand_name = g.brand_name and p.generic_name = g.generic_name
    where not g.is_national and p.item_type is distinct from 'supply'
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
union all
select 'faers', 'Primary suspect, matched through RxNav name search', count(*),
       count(*) filter (where match_method in ('active_ingredient_rxnav', 'drug_name_rxnav')) from faers_primary
union all
select 'partd', 'Spending USD on supplies, not drugs (left out of the rows below)',
       sum(total_spending_usd)::bigint,
       (sum(total_spending_usd) filter (where is_supply))::bigint
from partd_all
union all
select 'partd', 'Brand and generic name pairs, drugs (annual file)',
       count(distinct (brand_name, generic_name)),
       count(distinct (brand_name, generic_name)) filter (where is_matched)
from partd_annual
union all
select 'partd', 'Spending USD on drugs, all years (annual file)',
       sum(total_spending_usd)::bigint,
       (sum(total_spending_usd) filter (where is_matched))::bigint
from partd_annual
union all
select 'partd', 'Spending USD, matched on brand name (as written or without device names)',
       sum(total_spending_usd)::bigint,
       (sum(total_spending_usd) filter (where match_method in ('brand_name', 'brand_name_device')))::bigint
from partd_annual
union all
select 'partd', 'Spending USD, matched through RxNav name search',
       sum(total_spending_usd)::bigint,
       (sum(total_spending_usd) filter (where match_method in ('generic_name_rxnav', 'brand_name_rxnav')))::bigint
from partd_annual
union all
select 'partd', 'Spending USD, matched after spelling out or completing CMS names (medium)',
       sum(total_spending_usd)::bigint,
       (sum(total_spending_usd) filter (where match_method = 'generic_name_expanded'))::bigint
from partd_annual
union all
select 'partd', 'Spending USD, matched on stripped name (medium)',
       sum(total_spending_usd)::bigint,
       (sum(total_spending_usd) filter (where match_method = 'name_stripped'))::bigint
from partd_annual
union all
select 'partd', 'Drug cost USD, state rows, drugs (geography file)',
       sum(total_drug_cost_usd)::bigint,
       (sum(total_drug_cost_usd) filter (where is_matched))::bigint
from partd_state
union all
select 'nlem', 'Medicines (distinct names)',
       count(distinct medicine), count(distinct medicine) filter (where is_matched)
from nlem
union all
select 'nlem', 'Formulations', count(*), count(*) filter (where is_matched) from nlem
union all
select 'nppa', 'Ceiling prices (formulations)', count(*), count(*) filter (where is_matched) from nppa
union all
select 'nppa', 'Ceiling prices, matched through RxNav name search', count(*),
       count(*) filter (where match_method = 'rxnav_search') from nppa
