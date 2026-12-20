-- One row per Victorian LGA (current, ASGS 2026), with every key other sources use (D7):
--   lga_code_2026  boundaries / map (S11)
--   lga_code_2021  Census 2021 (S05-S06) and SEIFA 2021 (S09)
--   lga            the name in the rent data (S01, stg_rent.lga) and the display name
-- Marts join other sources to this table by code; never by free-text name.

with lga26 as (
    select * from {{ ref('stg_lga_2026') }}
),

code_changes as (
    select * from {{ ref('lga_code_changes_2021_2026') }}
),

mapped as (
    select
        lga26.lga_code_2026,
        coalesce(cc.lga_code_2021, lga26.lga_code_2026) as lga_code_2021,
        {{ harmonise_lga_name('lga26.lga_name_abs_2026') }} as lga,
        lga26.lga_name_abs_2026,
        lga26.area_sqkm,
        lga26.centre_lon,
        lga26.centre_lat
    from lga26
    left join code_changes cc on cc.lga_code_2026 = lga26.lga_code_2026
),

rent_regions as (
    select distinct lga, region from {{ ref('stg_rent') }}
)

select
    m.lga_code_2026,
    m.lga_code_2021,
    m.lga,
    m.lga_name_abs_2026,
    l21.lga_name_abs_2021,
    r.region,
    r.region like '%Metro' as is_metro,
    m.area_sqkm,
    m.centre_lon,
    m.centre_lat
from mapped m
left join {{ ref('stg_lga_2021') }} l21 on l21.lga_code_2021 = m.lga_code_2021
left join rent_regions r on r.lga = m.lga
