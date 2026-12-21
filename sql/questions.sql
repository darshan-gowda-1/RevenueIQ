-- 01 | How many customers, buyers and sales dollars were observed?
SELECT count(*) customers,sum(conversion) buyers,sum(spend) sales FROM customer_trial;
-- 02 | What was each campaign's purchase rate?
SELECT arm,n,buyers,rate FROM arm_stats ORDER BY rate DESC;
-- 03 | How much revenue per assigned customer did each email add?
SELECT a.arm,a.rpc-b.rpc incremental_rpc FROM arm_stats a CROSS JOIN arm_stats b WHERE b.arm='Control' AND a.arm<>b.arm;
-- 04 | How do funnel stages compare by campaign?
SELECT arm,visits::numeric/n visit_rate,buyers::numeric/nullif(visits,0) post_visit_rate FROM arm_stats;
-- 05 | What was the average spend of paying customers?
SELECT arm,sales/nullif(buyers,0) per_buyer FROM arm_stats;
-- 06 | How does prior channel relate to spending?
SELECT channel,avg(history) prior,avg(spend) experiment FROM customer_trial GROUP BY channel;
-- 07 | What portion of experiment sales came from the highest prior spenders?
WITH ranked AS (SELECT spend,ntile(10) OVER(ORDER BY history DESC,customer_id) tier FROM customer_trial)
SELECT sum(spend) FILTER(WHERE tier=1)/sum(spend) share FROM ranked;
-- 08 | Which segments generated the most revenue?
SELECT cohort,sum(spend) sales,rank() OVER(ORDER BY sum(spend) DESC) position FROM customer_trial GROUP BY cohort;
-- 09 | How does recency relate to conversion?
SELECT recency,count(*) n,avg(conversion) rate FROM customer_trial GROUP BY recency ORDER BY recency;
-- 10 | Where are the largest adjacent recency changes?
WITH r AS (SELECT recency,avg(conversion) rate FROM customer_trial GROUP BY recency)
SELECT recency,rate-lag(rate) OVER(ORDER BY recency) difference FROM r ORDER BY recency;
-- 11 | Does channel mix differ across assignments?
SELECT arm,channel,count(*)::numeric/sum(count(*)) OVER(PARTITION BY arm) share FROM customer_trial GROUP BY arm,channel;
-- 12 | What is the absolute conversion lift by customer segment?
WITH rates AS (SELECT cohort,arm,avg(conversion) rate FROM customer_trial GROUP BY cohort,arm)
SELECT r.cohort,r.arm,r.rate-c.rate lift FROM rates r JOIN rates c USING(cohort) WHERE c.arm='Control' AND r.arm<>'Control';
-- 13 | Which prior purchase combinations are most common?
SELECT mens,womens,count(*) n,avg(spend) rpc FROM customer_trial GROUP BY mens,womens ORDER BY n DESC;
-- 14 | Which campaign ranks first in each geographic category?
WITH r AS (SELECT area,arm,dense_rank() OVER(PARTITION BY area ORDER BY avg(spend) DESC) pos FROM customer_trial GROUP BY area,arm)
SELECT area,arm FROM r WHERE pos=1;
-- 15 | How do new and returning customers convert?
SELECT newbie,arm,count(*) n,avg(conversion) rate FROM customer_trial GROUP BY newbie,arm;
-- 16 | What is the median purchase value among buyers?
SELECT arm,percentile_cont(.5) WITHIN GROUP(ORDER BY spend) median FROM customer_trial WHERE conversion=1 GROUP BY arm;
-- 17 | How heavy is the spending tail?
SELECT arm,percentile_cont(ARRAY[.75,.9,.99]) WITHIN GROUP(ORDER BY spend) quantiles FROM customer_trial WHERE spend>0 GROUP BY arm;
-- 18 | How many buyers account for 80 percent of sales?
WITH p AS (SELECT row_number() OVER w pos,sum(spend) OVER w/sum(spend) OVER() share FROM customer_trial WHERE spend>0 WINDOW w AS (ORDER BY spend DESC,customer_id))
SELECT min(pos) buyers FROM p WHERE share>=.8;
-- 19 | How many visitors did not convert?
SELECT arm,count(*) FILTER(WHERE visit=1 AND conversion=0) dropoffs FROM customer_trial GROUP BY arm;
-- 20 | Are test assignments balanced on prior activity?
SELECT arm,avg(history) prior,avg(recency) months,avg(newbie) new_share FROM customer_trial GROUP BY arm;
-- 21 | Which channel and campaign pairs have negative observed revenue lift?
WITH r AS (SELECT channel,arm,avg(spend) rpc FROM customer_trial GROUP BY channel,arm)
SELECT a.channel,a.arm,a.rpc-b.rpc lift FROM r a JOIN r b USING(channel) WHERE b.arm='Control' AND a.rpc<b.rpc;
-- 22 | How sensitive is unit profit to contact cost at assumed 40 percent margin?
SELECT a.arm,c.cost,(a.rpc-b.rpc)*.4-c.cost unit_profit FROM arm_stats a CROSS JOIN arm_stats b CROSS JOIN generate_series(0,.5,.05) c(cost) WHERE b.arm='Control' AND a.arm<>b.arm;
-- 23 | At what send price would incremental gross profit break even?
SELECT a.arm,m.margin,(a.rpc-b.rpc)*m.margin break_even FROM arm_stats a CROSS JOIN arm_stats b CROSS JOIN (VALUES(.2),(.4),(.6)) m(margin) WHERE b.arm='Control' AND a.arm<>b.arm;
-- 24 | What are the segment and channel subtotals?
SELECT cohort,channel,count(*) n,sum(spend) sales FROM customer_trial GROUP BY ROLLUP(cohort,channel);
-- 25 | What share of campaign sales did each spending band generate?
SELECT arm,history_segment,sum(spend)/sum(sum(spend)) OVER(PARTITION BY arm) share FROM customer_trial GROUP BY arm,history_segment;
-- 26 | What is the correlation of prior and experiment spending?
SELECT arm,corr(history,spend) correlation FROM customer_trial GROUP BY arm;
-- 27 | What is the observed lift for recent versus lapsed customers?
SELECT CASE WHEN recency<=6 THEN '1-6' ELSE '7-12' END months,avg(conversion) FILTER(WHERE arm='Men')-avg(conversion) FILTER(WHERE arm='Control') lift FROM customer_trial GROUP BY 1;
-- 28 | Which geography and channel cells have fewer than 20 buyers?
SELECT area,channel,arm,sum(conversion) buyers FROM customer_trial GROUP BY area,channel,arm HAVING sum(conversion)<20;
-- 29 | Are any assignments missing outcomes?
SELECT count(*) missing FROM fact_campaign_assignment a WHERE NOT EXISTS(SELECT 1 FROM fact_campaign_outcome o WHERE o.customer_id=a.customer_id);
-- 30 | How rare is purchase in each modelling split?
SELECT split,count(*) n,sum(conversion) buyers,avg(conversion) prevalence FROM customer_trial GROUP BY split;
-- 31 | Which segment has the largest share of prior multichannel customers?
SELECT cohort,avg((channel='Multichannel')::integer) share FROM customer_trial GROUP BY cohort ORDER BY share DESC LIMIT 1;
-- 32 | Are any recency buckets missing in any arm?
WITH RECURSIVE months(m) AS (VALUES(1) UNION ALL SELECT m+1 FROM months WHERE m<12)
SELECT a.arm,m,count(t.customer_id) n FROM months CROSS JOIN dim_campaign a LEFT JOIN customer_trial t ON t.arm=a.arm AND t.recency=m GROUP BY a.arm,m ORDER BY a.arm,m;
-- 33 | How many baseline profiles repeat using the main behavioural fields?
WITH p AS (SELECT recency,history,mens,womens,area,newbie,channel,count(*) n FROM customer_trial GROUP BY 1,2,3,4,5,6,7)
SELECT count(*) profiles,sum(n-1) additional_rows FROM p WHERE n>1;
-- 34 | Which product history has the largest conversion difference between emails?
SELECT mens,womens,avg(conversion) FILTER(WHERE arm='Men')-avg(conversion) FILTER(WHERE arm='Women') gap FROM customer_trial GROUP BY mens,womens ORDER BY gap DESC;
-- 35 | How does PostgreSQL retrieve the buyer subset?
EXPLAIN (ANALYZE,BUFFERS) SELECT customer_id FROM fact_campaign_outcome WHERE conversion=1;
