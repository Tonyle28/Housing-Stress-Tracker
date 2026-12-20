-- Staging for S05 (Census 2021 G02). One row per Victorian LGA (2021 boundaries), medians as columns.
-- Special areas (codes 29xxx: unincorporated, no usual address, migratory) are dropped.
-- Census is August 2021: to compare with later rents, uplift incomes in the mart (e.g. by WPI), never here.

select
    lga_code,
    lga_name as lga_name_abs_2021,
    {{ harmonise_lga_name('lga_name') }} as lga,
    max(case when measure_code = '4' then value end) as median_household_income_weekly,
    max(case when measure_code = '3' then value end) as median_family_income_weekly,
    max(case when measure_code = '2' then value end) as median_personal_income_weekly,
    max(case when measure_code = '6' then value end) as median_rent_weekly,
    max(case when measure_code = '5' then value end) as median_mortgage_monthly,
    max(case when measure_code = '1' then value end) as median_age,
    max(case when measure_code = '8' then value end) as avg_household_size,
    max(case when measure_code = '7' then value end) as avg_persons_per_bedroom
from {{ source('landing', 's05_census_g02') }}
where lga_code not like '29%'
group by all
