-- One row per NLEM 2022 medicine entry and formulation (dosage form and strength).
-- Footnote marks after a name: * or ** says the medicine is also listed in another section
-- (the entry appears under both section numbers, so count medicines by name); # says a
-- footnote limits its use, for example "only for chemoprophylaxis".

select
    section_no,
    trim(regexp_replace(medicine, '[*#]+', '', 'g'))         as medicine,
    medicine                                                 as medicine_as_printed,
    medicine like '%*%'                                      as is_listed_in_another_section,
    medicine like '%#%'                                      as has_use_restriction_note,
    level_of_care,
    level_of_care like '%P%'                                 as is_primary_care,
    level_of_care like '%S%'                                 as is_secondary_care,
    level_of_care like '%T%'                                 as is_tertiary_care,
    cast(formulation_no as integer)                          as formulation_no,
    nullif(dosage_form_strength, '')                         as dosage_form_strength,
    cast(split_part(section_no, '.', 1) as integer)          as section_number,
    section_name,
    nullif(subsection_name, '')                              as subsection_name,
    edition,
    notification,
    cast(notified_on as date)                                as notified_on,
    cast(page as integer)                                    as pdf_page,
    _source_file
from {{ source('lake', 'nlem') }}
