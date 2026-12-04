-- One row per brand, generic, manufacturer and year. The file holds 5 years as side-by-side
-- columns (tot_spndng_2020 ... tot_spndng_2024); they are unpivoted by pattern, so next year's
-- file (2021 to 2025) loads without changes. A year where the drug had no data has no row.
-- mftr_name 'Overall' is the drug's total across manufacturers: use only those rows for drug
-- totals, or every multi-manufacturer drug is counted twice.

with long as (
    unpivot {{ source('lake', 'partd_spending_by_drug') }}
    on columns('^(tot_spndng|tot_dsg_unts|tot_clms|tot_benes|avg_spnd_per_dsg_unt_wghtd|avg_spnd_per_clm|avg_spnd_per_bene|outlier_flag)_\d{4}$')
    into name metric_year value metric_value
),

split as (
    select
        brnd_name,
        gnrc_name,
        tot_mftr,
        mftr_name,
        _source_file,
        regexp_extract(metric_year, '^(.+)_(\d{4})$', 1)         as metric,
        cast(regexp_extract(metric_year, '_(\d{4})$', 1) as integer) as year,
        nullif(trim(metric_value), '')                            as metric_value
    from long
)

select
    trim(brnd_name)                                     as brand_name,
    trim(gnrc_name)                                     as generic_name,
    trim(mftr_name)                                     as manufacturer_name,
    trim(mftr_name) = 'Overall'                         as is_overall,
    try_cast(tot_mftr as integer)                       as manufacturer_count,
    year,
    try_cast(max(metric_value) filter (where metric = 'tot_spndng') as decimal(18, 2))   as total_spending_usd,
    try_cast(max(metric_value) filter (where metric = 'tot_dsg_unts') as decimal(18, 3)) as dosage_units,
    try_cast(max(metric_value) filter (where metric = 'tot_clms') as bigint)             as claims,
    try_cast(max(metric_value) filter (where metric = 'tot_benes') as bigint)            as beneficiaries,
    try_cast(max(metric_value) filter (where metric = 'avg_spnd_per_dsg_unt_wghtd') as double) as avg_spend_per_dosage_unit_usd,
    try_cast(max(metric_value) filter (where metric = 'avg_spnd_per_clm') as double)     as avg_spend_per_claim_usd,
    try_cast(max(metric_value) filter (where metric = 'avg_spnd_per_bene') as double)    as avg_spend_per_beneficiary_usd,
    max(metric_value) filter (where metric = 'outlier_flag') = '1'                       as is_price_outlier,
    _source_file
from split
group by all
having max(metric_value) filter (where metric = 'tot_spndng') is not null
