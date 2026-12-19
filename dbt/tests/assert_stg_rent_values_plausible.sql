-- Weekly median rent should lie in a plausible AU$ range and counts must be positive.
-- Observed on the Jun 2026 file: 50 to 1,595. Bounds are wide on purpose; tighten with evidence.
select lga, dwelling_type, quarter, lettings_count, median_rent_weekly
from {{ ref('stg_rent') }}
where not is_suppressed
  and (median_rent_weekly not between 20 and 3000 or lettings_count <= 0)
