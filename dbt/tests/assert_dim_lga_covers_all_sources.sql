-- Every LGA in every source must find exactly one dim_lga row, and dim_lga must have 79 rows.
with checks as (
    select 'rent' as source, lga as key from (select distinct lga from {{ ref('stg_rent') }})
    where lga not in (select lga from {{ ref('dim_lga') }})
    union all
    select 'affordable_lettings', lga from (select distinct lga from {{ ref('stg_affordable_lettings') }})
    where lga not in (select lga from {{ ref('dim_lga') }})
    union all
    select 'census_g02', lga_code from {{ ref('stg_census_medians') }}
    where lga_code not in (select lga_code_2021 from {{ ref('dim_lga') }})
    union all
    select 'seifa', lga_code from {{ ref('stg_seifa') }}
    where lga_code not in (select lga_code_2021 from {{ ref('dim_lga') }})
    union all
    select 'lga_2021', lga_code_2021 from {{ ref('stg_lga_2021') }}
    where lga_code_2021 not in (select lga_code_2021 from {{ ref('dim_lga') }})
    union all
    select 'row_count', cast(count(*) as varchar) from {{ ref('dim_lga') }} having count(*) <> 79
)
select * from checks
