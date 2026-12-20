-- Staging for S12 (Victorian Housing Register, state level). Cleaning only.
-- Grain: applicant_group x application_subset x table_id x category x quarter.
-- The source revises recent quarters, so each quarter takes its value from the latest snapshot
-- that shows it. Older snapshots stay in the landing table for audit.

with ranked as (
    select
        *,
        row_number() over (
            partition by applicant_group, application_subset, table_id, category, quarter
            order by snapshot_at desc
        ) as snapshot_rank
    from {{ source('landing', 's12_vhr') }}
)

select
    applicant_group,
    application_subset,
    table_id,
    category,
    cast(is_total as boolean) as is_total,
    cast(quarter as date) as quarter,
    cast(value as integer) as value,
    cast(is_suppressed as boolean) as is_suppressed,
    cast(row_order as integer) as row_order,
    cast(snapshot_at as timestamp) as snapshot_at
from ranked
where snapshot_rank = 1
