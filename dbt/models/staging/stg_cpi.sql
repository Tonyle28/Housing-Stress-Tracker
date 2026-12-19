-- Staging for S04 (ABS CPI, Melbourne, All groups, quarterly). Cleaning only.
-- Grain: one row per quarter (quarter-end date, same convention as stg_rent).
-- Note: the quarterly index is a quarter average, so 2025-Q3 is 99.66; only the monthly Sep 2025 is 100.

select
    cast(quarter as date) as quarter,
    cast(cpi_index as double) as cpi_index
from {{ source('landing', 's04_cpi_melbourne') }}
