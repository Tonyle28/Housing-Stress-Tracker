-- Staging for S02 (Homes Victoria moving annual median rent by suburb group). Cleaning only.
-- Grain: suburb_group x dwelling_type x quarter. Values cover the 12 months ending `quarter`.
-- Suburb groups are not ABS suburbs and do not nest in LGAs; mapping comes with Rent Finder (Phase 1.5).

select
    region as hv_region,
    suburb_group,
    dwelling_type,
    cast(quarter as date) as quarter,
    cast(lettings_count_12m as integer) as lettings_count_12m,
    cast(median_rent_weekly_12m as integer) as median_rent_weekly_12m,
    cast(is_suppressed as boolean) as is_suppressed,
    regexp_extract(dwelling_type, '^(\d)', 1)::integer as bedrooms,
    case when dwelling_type like '%flat' then 'flat'
         when dwelling_type like '%house' then 'house'
         else 'all' end as property_type
from {{ source('landing', 's02_moving_annual_rent_suburb') }}
