select cohort, arm, count(*) as customers, sum(spend) as sales,
       avg(spend) as rpc, avg(conversion) as rate
from {{ source('riq','customer_trial') }} group by cohort,arm
