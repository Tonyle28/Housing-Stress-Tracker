-- WPI quarters must be consecutive (no gaps) and the index must be positive.
with ordered as (
    select
        quarter,
        wpi_index,
        lag(quarter) over (order by quarter) as prev_quarter
    from {{ ref('stg_wpi') }}
)

select quarter, prev_quarter, wpi_index
from ordered
where wpi_index <= 0
   or (prev_quarter is not null and date_diff('month', prev_quarter, quarter) not between 2 and 3)
