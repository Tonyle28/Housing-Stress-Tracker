-- Sanity bounds for 2021 Victorian LGA medians (AU$/week): catches a wrong measure code or unit.
select lga, median_household_income_weekly, median_rent_weekly
from {{ ref('stg_census_medians') }}
where median_household_income_weekly not between 500 and 5000
   or median_rent_weekly not between 100 and 1500
