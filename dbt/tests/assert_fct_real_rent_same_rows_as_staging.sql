-- The mart must keep exactly the rows of stg_rent: no rows lost (e.g. no CPI for the base quarter)
-- and none duplicated by a join. Returns keys that do not appear exactly once on both sides.
with s as (
    select lga, dwelling_type, quarter, count(*) as n from {{ ref('stg_rent') }} group by 1, 2, 3
),

f as (
    select lga, dwelling_type, quarter, count(*) as n from {{ ref('fct_real_rent_lga') }} group by 1, 2, 3
)

select
    coalesce(s.lga, f.lga) as lga,
    coalesce(s.dwelling_type, f.dwelling_type) as dwelling_type,
    coalesce(s.quarter, f.quarter) as quarter,
    s.n as staging_rows,
    f.n as mart_rows
from s
full outer join f using (lga, dwelling_type, quarter)
where coalesce(s.n, 0) <> 1 or coalesce(f.n, 0) <> 1
