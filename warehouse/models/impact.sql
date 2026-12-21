with p as (select * from {{ ref('performance') }})
select a.cohort,a.arm,a.rate-b.rate as conversion_lift,a.rpc-b.rpc as revenue_lift
from p a join p b using (cohort) where b.arm='Control' and a.arm<>'Control'
