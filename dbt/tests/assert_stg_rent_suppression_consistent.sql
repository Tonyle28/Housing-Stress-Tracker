-- A suppressed cell must have NULL count and NULL median (never 0); a visible cell must have both.
select lga, dwelling_type, quarter, is_suppressed, lettings_count, median_rent_weekly
from {{ ref('stg_rent') }}
where (is_suppressed and (lettings_count is not null or median_rent_weekly is not null))
   or (not is_suppressed and (lettings_count is null or median_rent_weekly is null))
