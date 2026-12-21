-- All objects live in a dedicated schema. Rebuilds refresh the rows in a transaction.
CREATE SCHEMA IF NOT EXISTS riq;
SET search_path TO riq,public;
CREATE TABLE IF NOT EXISTS raw_customers (
 customer_id integer primary key,recency smallint,history_segment text,history numeric(12,2),
 mens smallint,womens smallint,area text,newbie smallint,channel text,arm text,
 visit smallint,conversion smallint,spend numeric(12,2),split text,cohort text);
CREATE TABLE IF NOT EXISTS dim_channel(channel text primary key);
CREATE TABLE IF NOT EXISTS dim_campaign(arm text primary key,contact boolean not null);
CREATE TABLE IF NOT EXISTS dim_customer_segment(cohort text primary key);
CREATE TABLE IF NOT EXISTS dim_customer (
 customer_id integer primary key,recency smallint check(recency between 1 and 12),
 history_segment text,history numeric(12,2),mens smallint,womens smallint,area text,newbie smallint,
 channel text references dim_channel,cohort text references dim_customer_segment,split text);
CREATE TABLE IF NOT EXISTS fact_campaign_assignment(
 customer_id integer primary key references dim_customer, arm text not null references dim_campaign);
CREATE TABLE IF NOT EXISTS fact_campaign_outcome(
 customer_id integer primary key references fact_campaign_assignment,visit smallint,conversion smallint,
 spend numeric(12,2),check(visit>=conversion and spend>=0));
CREATE OR REPLACE PROCEDURE refresh_star() LANGUAGE plpgsql AS $$
BEGIN
 DELETE FROM fact_campaign_outcome;
 DELETE FROM fact_campaign_assignment;
 DELETE FROM dim_customer;
 DELETE FROM dim_customer_segment;
 DELETE FROM dim_campaign;
 DELETE FROM dim_channel;
 INSERT INTO dim_channel SELECT DISTINCT channel FROM raw_customers;
 INSERT INTO dim_campaign SELECT DISTINCT arm,arm<>'Control' FROM raw_customers;
 INSERT INTO dim_customer_segment SELECT DISTINCT cohort FROM raw_customers;
 INSERT INTO dim_customer SELECT customer_id,recency,history_segment,history,mens,womens,area,newbie,channel,cohort,split FROM raw_customers;
 INSERT INTO fact_campaign_assignment SELECT customer_id,arm FROM raw_customers;
 INSERT INTO fact_campaign_outcome SELECT customer_id,visit,conversion,spend FROM raw_customers;
END $$;
CREATE INDEX IF NOT EXISTS cohort_ix ON dim_customer(cohort,channel);
CREATE INDEX IF NOT EXISTS buyers_ix ON fact_campaign_outcome(customer_id) WHERE conversion=1;
CREATE OR REPLACE VIEW customer_trial AS
 SELECT c.*,a.arm,o.visit,o.conversion,o.spend FROM dim_customer c
 JOIN fact_campaign_assignment a USING(customer_id) JOIN fact_campaign_outcome o USING(customer_id);
CREATE MATERIALIZED VIEW IF NOT EXISTS arm_stats AS
 SELECT arm,count(*) n,sum(visit) visits,sum(conversion) buyers,sum(spend) sales,avg(conversion) rate,avg(spend) rpc
 FROM customer_trial GROUP BY arm WITH NO DATA;
