-- S02 and S03: one row per key; suppressed cells are NULL (never 0) and visible cells have values.
select 's03 duplicate' as problem, lga as k, dwelling_type, quarter
from {{ ref('stg_affordable_lettings') }} group by all having count(*) > 1
union all
select 's03 suppression', lga, dwelling_type, quarter from {{ ref('stg_affordable_lettings') }}
where (is_suppressed and affordable_lettings is not null) or (not is_suppressed and affordable_lettings is null)
   or affordable_share not between 0 and 1
union all
select 's02 duplicate', suburb_group, dwelling_type, quarter
from {{ ref('stg_suburb_rents') }} group by all having count(*) > 1
union all
select 's02 suppression', suburb_group, dwelling_type, quarter from {{ ref('stg_suburb_rents') }}
where (is_suppressed and median_rent_weekly_12m is not null) or (not is_suppressed and median_rent_weekly_12m is null)
