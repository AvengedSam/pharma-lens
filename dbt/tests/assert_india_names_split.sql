-- Every NLEM and NPPA medicine name must be in the india_name_parts seed. A miss means a new
-- notification was landed without re-running `python -m pharma_lens ingest rxnav-names`.

select medicine
from (
    select medicine from {{ ref('stg_nlem__formulations') }}
    union
    select medicine from {{ ref('stg_nppa__ceiling_prices') }}
)
where medicine not in (select medicine from {{ ref('india_name_parts') }})
