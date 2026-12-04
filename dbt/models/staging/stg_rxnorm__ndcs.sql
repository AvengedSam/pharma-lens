-- NDCs that RxNorm normalises to 11 digits, with the product (SCD, SBD or pack) they belong to.

select distinct
    atv   as ndc,
    rxcui as product_rxcui
from {{ source('lake', 'rxnorm_rxnsat') }}
where sab = 'RXNORM'
  and atn = 'NDC'
  and regexp_full_match(atv, '\d{11}')
