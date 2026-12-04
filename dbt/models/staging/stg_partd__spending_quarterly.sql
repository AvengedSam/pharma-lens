-- One row per brand, generic, manufacturer and year. Figures are year to date: "2026 (Q1-Q2)"
-- covers January to June. As in the annual file, 'Overall' rows are the drug totals.
-- drug_uses (a plain-language description) is not carried: the pipeline keeps numbers only.

select
    trim(brnd_name)                                        as brand_name,
    trim(gnrc_name)                                        as generic_name,
    trim(mftr_name)                                        as manufacturer_name,
    trim(mftr_name) = 'Overall'                            as is_overall,
    try_cast(tot_mftr as integer)                          as manufacturer_count,
    -- landing renames the reserved word Year to _year; values look like "2025 (Q1-Q4)"
    cast(regexp_extract(_year, '^(\d{4})', 1) as integer)  as year,
    cast(regexp_extract(_year, 'Q\d-Q(\d)', 1) as integer) as through_quarter,
    try_cast(tot_spndng as decimal(18, 2))                 as total_spending_usd,
    try_cast(tot_clms as bigint)                           as claims,
    try_cast(tot_benes as bigint)                          as beneficiaries,
    try_cast(avg_spnd_per_clm as double)                   as avg_spend_per_claim_usd,
    try_cast(avg_spnd_per_bene as double)                  as avg_spend_per_beneficiary_usd,
    _source_file
from {{ source('lake', 'partd_spending_quarterly') }}
