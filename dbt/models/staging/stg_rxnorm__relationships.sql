-- RxNorm relationships, renamed so each row reads "from_rxcui <relation> to_rxcui".
-- In the RRF file the relation (RELA) describes RXCUI2 relative to RXCUI1, for example
-- RXCUI1 = an SCD, RELA = tradename_of, RXCUI2 = an SBD means "the SBD is a tradename of the SCD".

select distinct
    rxcui2 as from_rxcui,
    rela   as relation,
    rxcui1 as to_rxcui
from {{ source('lake', 'rxnorm_rxnrel') }}
where sab = 'RXNORM'
  and rela is not null
  and rela in (
      'tradename_of', 'contained_in', 'constitutes', 'ingredient_of',
      'has_form', 'part_of', 'has_tradename'
  )
