-- Every lga x dwelling_type must have the full set of quarters, and there must be exactly 79 LGAs.
-- Catches a truncated download or a parser that drops columns or rows.
with quarters as (
    select count(distinct quarter) as n_quarters from {{ ref('stg_rent') }}
),

per_series as (
    select lga, dwelling_type, count(*) as n
    from {{ ref('stg_rent') }}
    group by 1, 2
),

lgas as (
    select count(distinct lga) as n_lgas from {{ ref('stg_rent') }}
)

select 'series with missing quarters' as problem, lga, dwelling_type, n as value
from per_series, quarters
where per_series.n <> quarters.n_quarters

union all

select 'LGA count is not 79', null, null, n_lgas
from lgas
where n_lgas <> 79
