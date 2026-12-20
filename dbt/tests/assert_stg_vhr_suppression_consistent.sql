-- '<5' cells are NULL (never 0); every other cell has a value; Total rows are never suppressed.
select *
from {{ ref('stg_vhr') }}
where (is_suppressed and value is not null)
   or (not is_suppressed and value is null)
   or (is_total and is_suppressed)
   or value < 0
