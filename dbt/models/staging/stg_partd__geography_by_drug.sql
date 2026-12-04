-- One row per year, geography (the national total or a state) and drug, by prescriber location.
-- CMS blanks counts under 11: the beneficiary count and the 65-and-over figures can be null
-- (flag '*' = suppressed, '#' = blanked so a suppressed figure can't be worked out). Claims and
-- cost are never blank. Totals use the national rows; the state rows are for the map.

select
    -- the folder date is CMS's catalogue date for the data year (2024-12-01 = data year 2024,
    -- matching DY24 in the CMS file name kept in the load log)
    year(cast(_period as date))                       as year,
    trim(prscrbr_geo_lvl)                             as geo_level,
    trim(prscrbr_geo_lvl) = 'National'                as is_national,
    nullif(trim(prscrbr_geo_cd), '')                  as state_fips,
    nullif(trim(prscrbr_geo_desc), '')                as state_name,
    trim(brnd_name)                                   as brand_name,
    trim(gnrc_name)                                   as generic_name,
    try_cast(tot_prscrbrs as bigint)                  as prescribers,
    try_cast(tot_clms as bigint)                      as claims,
    try_cast(tot_30day_fills as decimal(18, 1))       as fills_30_day,
    try_cast(tot_drug_cst as decimal(18, 2))          as total_drug_cost_usd,
    try_cast(tot_benes as bigint)                     as beneficiaries,
    try_cast(ge65_tot_clms as bigint)                 as claims_65_plus,
    try_cast(ge65_tot_drug_cst as decimal(18, 2))     as total_drug_cost_65_plus_usd,
    try_cast(ge65_tot_benes as bigint)                as beneficiaries_65_plus,
    nullif(trim(ge65_sprsn_flag), '')                 as suppression_flag_65_plus,
    nullif(trim(ge65_bene_sprsn_flag), '')            as beneficiary_suppression_flag_65_plus,
    try_cast(lis_bene_cst_shr as decimal(18, 2))      as low_income_cost_share_usd,
    try_cast(nonlis_bene_cst_shr as decimal(18, 2))   as other_cost_share_usd,
    opioid_drug_flag = 'Y'                            as is_opioid,
    opioid_la_drug_flag = 'Y'                         as is_long_acting_opioid,
    antbtc_drug_flag = 'Y'                            as is_antibiotic,
    antpsyct_drug_flag = 'Y'                          as is_antipsychotic,
    _source_file
from {{ source('lake', 'partd_geography_by_drug') }}
