-- Index of Industrial Production, pharmaceuticals line, one row per base year and month.
-- The 2011-12 and 2022-23 series have different levels and can't be joined into one line:
-- compare growth_rate_pct (year on year), or show each series on its own.

with typed as (
    select
        base_year,
        cast(_year as integer)                  as calendar_year,
        _month                                  as month_name,
        month(strptime(_month, '%B'))           as month_number,
        sub_category                            as industry,
        try_cast(_index as double)              as index_value,
        try_cast(growth_rate as double)         as growth_rate_pct,
        _source_file
    from {{ source('lake', 'iip_pharma') }}
)

select
    base_year,
    calendar_year                                       as year,
    month_name,
    month_number                                        as month,
    make_date(calendar_year, month_number, 1)           as month_start,
    industry,
    index_value,
    growth_rate_pct,
    _source_file
from typed
