-- Every rent LGA must have Census figures and vice versa (79 each, after name harmonisation).
with rent as (select distinct lga from {{ ref('stg_rent') }}),
     census as (select lga from {{ ref('stg_census_medians') }})
select coalesce(r.lga, c.lga) as lga,
       case when c.lga is null then 'missing in Census' else 'missing in rent data' end as problem
from rent r
full outer join census c using (lga)
where r.lga is null or c.lga is null
