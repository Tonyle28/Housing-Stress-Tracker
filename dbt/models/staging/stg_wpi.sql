-- Staging for S08 (ABS Wage Price Index, Victoria, quarterly, Original). Cleaning only.
-- Grain: one row per quarter (quarter-end date, same convention as stg_rent and stg_cpi).

select
    cast(quarter as date) as quarter,
    cast(wpi_index as double) as wpi_index
from {{ source('landing', 's08_wpi_vic') }}
