-- Real (inflation-adjusted) rent and year-on-year change. Decision D15.
-- Grain: lga x dwelling_type x quarter (same rows as stg_rent; suppressed rows kept with NULLs).
-- Real rent is expressed in the dollars of the latest rent quarter (base_quarter), so the whole
-- history is restated when a new quarter arrives.

with rent as (

    select * from {{ ref('stg_rent') }}

),

cpi as (

    select * from {{ ref('stg_cpi') }}

),

base as (

    select
        quarter as base_quarter,
        cpi_index as base_cpi_index
    from cpi
    where quarter = (select max(quarter) from rent)

),

priced as (

    select
        rent.region,
        rent.lga,
        rent.dwelling_type,
        rent.bedrooms,
        rent.property_type,
        rent.quarter,
        rent.lettings_count,
        rent.median_rent_weekly,
        rent.is_suppressed,
        cpi.cpi_index,
        base.base_quarter,
        rent.median_rent_weekly * (base.base_cpi_index / cpi.cpi_index) as real_rent_weekly
    from rent
    left join cpi on rent.quarter = cpi.quarter
    cross join base

),

final as (

    select
        cur.* replace (round(cur.real_rent_weekly, 2) as real_rent_weekly),
        -- percent change against the same quarter one year earlier; NULL if either side is missing.
        -- Computed from unrounded values, then rounded.
        round((cur.median_rent_weekly / nullif(prev.median_rent_weekly, 0) - 1) * 100, 2) as nominal_yoy,
        round((cur.real_rent_weekly / nullif(prev.real_rent_weekly, 0) - 1) * 100, 2) as real_yoy
    from priced as cur
    left join priced as prev
        on cur.lga = prev.lga
        and cur.dwelling_type = prev.dwelling_type
        and prev.quarter = cast(cur.quarter - interval 1 year as date)

)

select * from final
