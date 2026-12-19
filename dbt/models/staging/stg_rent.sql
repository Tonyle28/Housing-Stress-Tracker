-- Staging for S01 (Homes Victoria median rents). Cleaning only: no business logic.
-- Grain: lga x dwelling_type x quarter. Suppressed rows are kept (values NULL, is_suppressed true).

with source as (

    select * from {{ source('landing', 's01_median_rent_lga') }}

),

cleaned as (

    select
        trim(region) as region,

        -- the source abbreviates one name; every other name is used as published
        case trim(lga)
            when 'Mornington Penin''a' then 'Mornington Peninsula'
            else trim(lga)
        end as lga,

        trim(dwelling_type) as dwelling_type,
        cast(quarter as date) as quarter,
        cast(lettings_count as integer) as lettings_count,
        cast(median_rent_weekly as integer) as median_rent_weekly,
        cast(is_suppressed as boolean) as is_suppressed
    from source

),

final as (

    select
        *,
        -- '3 bedroom house' -> 3 / 'house'; 'All properties' -> NULL / 'all'
        try_cast(regexp_extract(dwelling_type, '^(\d+) bedroom', 1) as integer) as bedrooms,
        case
            when dwelling_type like '% flat' then 'flat'
            when dwelling_type like '% house' then 'house'
            else 'all'
        end as property_type
    from cleaned

)

select * from final
