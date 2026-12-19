-- Grain must be unique: one row per lga x dwelling_type x quarter. Returns offending keys.
select lga, dwelling_type, quarter, count(*) as n
from {{ ref('stg_rent') }}
group by 1, 2, 3
having count(*) > 1
