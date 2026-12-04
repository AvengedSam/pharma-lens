-- The latest period each source covers, for the Data quality page.

select 'Medicare Part D spending' as source, 'CMS' as publisher, max(year)::varchar as latest_period,
       make_date(max(year), 12, 31) as latest_period_end, count(*) as rows
from {{ ref('stg_partd__spending_by_drug') }}
union all
select 'Medicare Part D by state', 'CMS', max(year)::varchar, make_date(max(year)::integer, 12, 31), count(*)
from {{ ref('stg_partd__geography_by_drug') }}
union all
select 'Medicaid drug utilization', 'CMS',
       max(year)::varchar || ' Q' || max(quarter) filter (where year = (select max(year) from {{ ref('stg_medicaid__utilization') }})),
       last_day(make_date(max(year), max(quarter) filter (where year = (select max(year) from {{ ref('stg_medicaid__utilization') }})) * 3, 1)),
       count(*)
from {{ ref('stg_medicaid__utilization') }}
union all
select 'FDA adverse event reports (FAERS)', 'FDA', upper(max(source_quarter)),
       last_day(make_date(left(max(source_quarter), 4)::integer, right(max(source_quarter), 1)::integer * 3, 1)),
       count(*)
from {{ ref('stg_faers__reports') }}
union all
select 'National List of Essential Medicines', 'Ministry of Health and Family Welfare', max(edition), max(notified_on), count(*)
from {{ ref('stg_nlem__formulations') }}
union all
select 'NPPA ceiling prices', 'NPPA', 'In force from ' || strftime(max(effective_from), '%d %b %Y'), max(effective_from), count(*)
from {{ ref('stg_nppa__ceiling_prices') }}
union all
select 'Jan Aushadhi sales', 'PIB', 'FY ' || max(financial_year), make_date(max(financial_year_start) + 1, 3, 31), count(*)
from {{ ref('stg_janaushadhi__sales') }}
union all
select 'Pharma production index (IIP)', 'MoSPI', strftime(max(month_start), '%b %Y'), last_day(max(month_start)), count(*)
from {{ ref('stg_iip__pharma_monthly') }}
