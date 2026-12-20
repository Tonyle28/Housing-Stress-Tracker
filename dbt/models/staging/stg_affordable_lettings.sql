-- Staging for S03 (Homes Victoria affordable new lettings by LGA). Cleaning only.
-- Grain: lga x dwelling_type x quarter. affordable_share is 0-1 (share of all new lettings that quarter).
-- "Affordable" = rent <= 30% of the gross income of a household on Centrelink payments.

select
    {{ harmonise_lga_name('lga') }} as lga,
    dwelling_type,
    cast(quarter as date) as quarter,
    cast(affordable_lettings as integer) as affordable_lettings,
    cast(affordable_share as double) as affordable_share,
    cast(is_suppressed as boolean) as is_suppressed
from {{ source('landing', 's03_affordable_lettings_lga') }}
