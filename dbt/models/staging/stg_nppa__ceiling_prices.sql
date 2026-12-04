-- One row per formulation per NPPA notification. The ceiling price is the legal maximum
-- price per unit (per tablet, per mL...) in rupees, before GST, in force from effective_from.

select
    notification,
    cast(notified_on as date)                                 as notified_on,
    cast(effective_from as date)                              as effective_from,
    scope,
    cast(sl_no as integer)                                    as sl_no,
    trim(regexp_replace(medicine, '[*#]+', '', 'g'))          as medicine,
    medicine                                                  as medicine_as_printed,
    dosage_form_strength,
    unit,
    cast(ceiling_price_inr as decimal(12, 2))                 as ceiling_price_inr,
    earlier_so_number,
    strptime(earlier_so_date, '%d-%m-%Y')::date               as earlier_so_date,
    cast(page as integer)                                     as pdf_page,
    _source_file
from {{ source('lake', 'nppa_ceiling_prices') }}
