{{ config(location=var('serving_dir') ~ '/drug_aliases.parquet') }}
-- Names to search by: RxNorm name, US brand and generic names, Indian names.

select a.alias, a.drug_key, min(a.alias_type) as alias_type
from {{ ref('dim_drug_alias') }} a
where a.drug_key in (select drug_key from {{ ref('drugs') }})
group by 1, 2
order by lower(a.alias), a.drug_key
