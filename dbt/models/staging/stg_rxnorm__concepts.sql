-- RxNorm's own concepts, one name each. TTY: IN ingredient, PIN precise ingredient (a salt),
-- MIN multiple ingredients, BN brand name, SCDC clinical drug component, SCD clinical drug,
-- SBD branded drug, GPCK/BPCK generic and branded packs.

select distinct
    rxcui,
    tty as term_type,
    str as name,
    _release as rxnorm_release
from {{ source('lake', 'rxnorm_rxnconso') }}
where sab = 'RXNORM'
  and suppress = 'N'
  and tty in ('IN', 'PIN', 'MIN', 'BN', 'SCDC', 'SCD', 'SBD', 'GPCK', 'BPCK')
