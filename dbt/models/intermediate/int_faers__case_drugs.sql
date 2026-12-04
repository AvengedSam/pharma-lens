-- One row per FAERS case and suspect drug, on the latest version of each case
-- (int_faers__cases). Suspect means FDA's role code PS (primary suspect) or SS (secondary
-- suspect); concomitant drugs and drugs that didn't match a drug_key are left out.
-- A drug named twice in one case counts once.

select distinct
    c.caseid,
    m.drug_key
from {{ ref('int_faers__cases') }} c
join {{ ref('stg_faers__drug_mentions') }} d on d.primaryid = c.primaryid
join {{ ref('int_faers__drug_name_map') }} m
  on m.active_ingredient_raw is not distinct from d.active_ingredient_raw
 and m.drug_name_raw is not distinct from d.drug_name_raw
where d.role in ('PS', 'SS')
  and m.drug_key is not null
