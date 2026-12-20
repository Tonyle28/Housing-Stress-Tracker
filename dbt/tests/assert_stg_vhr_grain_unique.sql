-- One row per applicant_group x application_subset x table_id x category x quarter.
select applicant_group, application_subset, table_id, category, quarter, count(*) as n
from {{ ref('stg_vhr') }}
group by all
having count(*) > 1
