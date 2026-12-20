-- One row per LGA x category combination in each long Census table.
select 'g33' as tbl, lga_code, income_band_code as a, household_composition_code as b, count(*) as n
from {{ ref('stg_census_household_income') }} group by all having count(*) > 1
union all
select 'g37', lga_code, tenure_code, dwelling_structure_code, count(*)
from {{ ref('stg_census_tenure') }} group by all having count(*) > 1
union all
select 'g40', lga_code, rent_band_code, landlord_code, count(*)
from {{ ref('stg_census_rent') }} group by all having count(*) > 1
