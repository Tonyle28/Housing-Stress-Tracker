-- Staging for S06 (Census 2021 G40): renting households by weekly rent band and landlord type.
-- Grain: lga_code x rent_band_code x landlord_code. '_T' codes are totals; '_N' = not stated.

select
    lga_code,
    {{ harmonise_lga_name('lga_name') }} as lga,
    rent_band_code,
    rent_band,
    {{ band_min('rent_band') }} as band_min_weekly,
    {{ band_max('rent_band') }} as band_max_weekly,
    landlord_code,
    landlord,
    cast(households as integer) as households
from {{ source('landing', 's06_census_g40') }}
where lga_code not like '29%'
