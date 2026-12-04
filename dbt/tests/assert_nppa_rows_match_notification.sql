-- Each NPPA notification must give exactly the rows its PDF lists, numbered 1..n with no gaps.
-- The expected counts are the last serial number printed in each notification.

with expected(notification, expected_rows) as (
    values ('so_1575_2026-03-25', 767)
),

actual as (
    select notification, count(*) as row_count, count(distinct sl_no) as distinct_sl_no, max(sl_no) as max_sl_no
    from {{ ref('stg_nppa__ceiling_prices') }}
    group by notification
)

select e.notification, e.expected_rows, a.row_count, a.distinct_sl_no, a.max_sl_no
from expected e
full outer join actual a using (notification)
where a.row_count is distinct from e.expected_rows
   or a.distinct_sl_no is distinct from e.expected_rows
   or a.max_sl_no is distinct from e.expected_rows
