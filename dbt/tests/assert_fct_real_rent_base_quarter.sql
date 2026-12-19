-- There is exactly one base quarter and it is the latest rent quarter.
select base_quarter
from {{ ref('fct_real_rent_lga') }}
group by base_quarter
having base_quarter <> (select max(quarter) from {{ ref('stg_rent') }})
