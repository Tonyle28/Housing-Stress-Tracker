-- Staging for S10 (ASGS 2021 LGAs, Victoria). Real LGAs only (special areas 29xxx dropped).
select
    lga_code as lga_code_2021,
    lga_name as lga_name_abs_2021,
    cast(area_sqkm as double) as area_sqkm
from {{ source('landing', 's10_lga_2021_vic') }}
where lga_code not like '29%'
