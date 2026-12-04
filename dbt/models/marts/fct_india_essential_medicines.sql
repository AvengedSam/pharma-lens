-- NLEM 2022: each formulation on India's National List of Essential Medicines, with its
-- section and level of care (P primary, S secondary, T tertiary).

select
    m.drug_key,
    f.medicine,
    f.dosage_form_strength,
    f.section_number,
    f.section_name,
    f.subsection_name,
    f.level_of_care,
    f.is_primary_care,
    f.is_secondary_care,
    f.is_tertiary_care,
    f.edition,
    f.notified_on
from {{ ref('stg_nlem__formulations') }} f
join {{ ref('int_india__drug_name_map') }} m using (medicine)
