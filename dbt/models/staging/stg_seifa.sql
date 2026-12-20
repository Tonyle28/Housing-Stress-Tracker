-- Staging for S09 (SEIFA 2021). One row per Victorian LGA (2021 boundaries), key measures as columns.
-- IRSD: lower score = more disadvantaged; decile 1 = most disadvantaged 10% of LGAs in Victoria.

select
    lga_code,
    {{ harmonise_lga_name('lga_name') }} as lga,
    max(case when index_code = 'IRSD' and measure_code = 'SCORE' then value end) as irsd_score,
    max(case when index_code = 'IRSD' and measure_code = 'RWSD' then value end)::integer as irsd_state_decile,
    max(case when index_code = 'IRSD' and measure_code = 'RWSR' then value end)::integer as irsd_state_rank,
    max(case when index_code = 'IRSAD' and measure_code = 'SCORE' then value end) as irsad_score,
    max(case when index_code = 'IRSAD' and measure_code = 'RWSD' then value end)::integer as irsad_state_decile,
    max(case when index_code = 'IER' and measure_code = 'SCORE' then value end) as ier_score,
    max(case when index_code = 'IER' and measure_code = 'RWSD' then value end)::integer as ier_state_decile,
    max(case when index_code = 'IEO' and measure_code = 'SCORE' then value end) as ieo_score,
    max(case when index_code = 'IEO' and measure_code = 'RWSD' then value end)::integer as ieo_state_decile,
    max(case when index_code = 'IRSD' and measure_code = 'URP' then value end)::integer as usual_resident_population
from {{ source('landing', 's09_seifa_2021_lga') }}
where lga_code not like '29%'
group by all
