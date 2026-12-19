-- Business rules for real rent and YoY. Returns rows that break any of them.
select lga, dwelling_type, quarter, is_suppressed, median_rent_weekly, real_rent_weekly, nominal_yoy, real_yoy
from {{ ref('fct_real_rent_lga') }}
where
    -- suppressed rows carry no derived numbers
    (is_suppressed and (real_rent_weekly is not null or nominal_yoy is not null or real_yoy is not null))
    -- visible rows always have a plausible real rent
    or (not is_suppressed and (real_rent_weekly is null or real_rent_weekly not between 30 and 3000))
    -- in the base quarter, real equals nominal
    or (quarter = base_quarter and not is_suppressed and abs(real_rent_weekly - median_rent_weekly) > 0.01)
    -- the two YoY measures are defined together
    or ((nominal_yoy is null) <> (real_yoy is null))
