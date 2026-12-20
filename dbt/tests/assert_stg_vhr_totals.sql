{{ config(severity='warn') }}
-- Rows should add up to their Total (each '<5' may hide 0-4). The source has small slips
-- (e.g. transfer bedrooms Jun-26 is 27 short), so this warns; the extractor stops on gaps > 1%.
with parts as (
    select applicant_group, application_subset, table_id, quarter,
           sum(value) as parts, count(*) filter (where is_suppressed) as hidden
    from {{ ref('stg_vhr') }}
    where not is_total
    group by all
),
totals as (
    select applicant_group, application_subset, table_id, quarter, value as total
    from {{ ref('stg_vhr') }}
    where is_total
)
select p.*, t.total, t.total - p.parts as gap
from parts p
join totals t using (applicant_group, application_subset, table_id, quarter)
where t.total - p.parts < 0 or t.total - p.parts > 4 * p.hidden
