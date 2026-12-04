-- NPPA ceiling prices: the legal maximum price (excluding GST) per formulation, from the
-- yearly notification. drug_key from int_india__drug_name_map.

select
    m.drug_key,
    p.medicine,
    p.dosage_form_strength,
    p.unit,
    p.ceiling_price_inr,
    p.notification,
    p.notified_on,
    p.effective_from,
    p.sl_no
from {{ ref('stg_nppa__ceiling_prices') }} p
join {{ ref('int_india__drug_name_map') }} m using (medicine)
