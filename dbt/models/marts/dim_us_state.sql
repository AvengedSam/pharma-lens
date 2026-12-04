-- The 50 states and DC, with a tile position for small grid maps.

select state_code, state_fips, state_name, tile_row, tile_col
from {{ ref('us_state_codes') }}
