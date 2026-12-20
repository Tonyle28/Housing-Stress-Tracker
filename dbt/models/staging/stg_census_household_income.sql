-- Staging for S06 (Census 2021 G33): households by weekly income band and household composition.
-- Grain: lga_code x income_band_code x household_composition_code. '_T' codes are totals.
-- Band '18' (partial income stated) and '_N' (not stated) have no bounds.

select
    lga_code,
    {{ harmonise_lga_name('lga_name') }} as lga,
    income_band_code,
    income_band,
    case when income_band_code = '1' then 0 else {{ band_min('income_band') }} end as band_min_weekly,
    case when income_band_code = '1' then 0 else {{ band_max('income_band') }} end as band_max_weekly,
    household_composition_code,
    household_composition,
    cast(households as integer) as households
from {{ source('landing', 's06_census_g33') }}
where lga_code not like '29%'
