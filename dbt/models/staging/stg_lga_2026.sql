-- Staging for S11 (ASGS 2026 LGAs, Victoria). Real LGAs only. Centre = ABS label point (WGS84).
select
    lga_code as lga_code_2026,
    lga_name as lga_name_abs_2026,
    cast(area_sqkm as double) as area_sqkm,
    cast(centre_lon as double) as centre_lon,
    cast(centre_lat as double) as centre_lat
from {{ source('landing', 's11_lga_2026_vic') }}
where lga_code not like '29%'
