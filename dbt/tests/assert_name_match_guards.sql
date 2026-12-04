-- Name matching guards that must hold. Returns a row for each miss.
--   Part D supplies never get a drug key, and pen needles are a supply
--   a cut-off word with two possible ingredients stays unresolved: "Sod Sul" could be
--   sodium sulfate or sodium sulfite
--   "Chlor" in a Part D name is chloride, so RxNav's answer (chlorine) is not used
--   FAERS food names don't match allergen skin-test extracts: BEEF stays unmatched

select brand_name || '|' || generic_name as name, 'supply with a drug key' as problem
from {{ ref('int_partd__drug_name_map') }}
where item_type = 'supply' and drug_key is not null

union all

select 'Pen Needles|Pen Needle, Diabetic', 'pen needles not flagged as a supply'
where not exists (
    select 1 from {{ ref('int_partd__drug_name_map') }}
    where brand_name = 'Pen Needles' and generic_name = 'Pen Needle, Diabetic' and item_type = 'supply'
)

union all

select generic_name || ' (' || part_name || ')', 'ambiguous cut-off word was completed'
from {{ ref('int_partd__generic_parts') }}
where part_name = 'sod sul' and resolved_by is not null

union all

select generic_name || ' (' || part_name || ')', 'RxNav answer used for a part the seed spells out'
from {{ ref('int_partd__generic_parts') }}
where part_name = 'chlor' and resolved_by = 'rxnav'

union all

select active_ingredient_raw || '|' || coalesce(drug_name_raw, ''), 'food name matched an allergen extract'
from {{ ref('int_faers__drug_name_map') }}
where active_ingredient_raw = 'BEEF' and drug_key is not null
