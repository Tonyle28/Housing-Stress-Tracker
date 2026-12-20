-- Staging for S06 (Census 2021 G37): occupied private dwellings by tenure/landlord and structure.
-- Grain: lga_code x tenure_code x dwelling_structure_code. '_T' = total, 'R_T' = all rented (subtotal).

select
    lga_code,
    {{ harmonise_lga_name('lga_name') }} as lga,
    tenure_code,
    tenure,
    dwelling_structure_code,
    dwelling_structure,
    cast(dwellings as integer) as dwellings
from {{ source('landing', 's06_census_g37') }}
where lga_code not like '29%'
