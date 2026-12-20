-- A changed code must be the same place: area in 2021 and 2026 within 1%.
select d.lga, l21.area_sqkm as area_2021, d.area_sqkm as area_2026
from {{ ref('dim_lga') }} d
join {{ ref('stg_lga_2021') }} l21 on l21.lga_code_2021 = d.lga_code_2021
where abs(l21.area_sqkm - d.area_sqkm) > 0.01 * d.area_sqkm
