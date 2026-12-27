-- Q1
SELECT count(*) AS delivered_orders FROM orders;
-- Q2
SELECT city, round(sum(gmv),2) AS gmv, round(sum(refund),2) AS refunds, round(sum(gmv-refund),2) AS net_gmv FROM orders WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;
-- Q3
SELECT round(100.0*count(*) FILTER (WHERE period='night')/count(*),2) AS night_share_pct, count(*) FILTER (WHERE period='night') AS night_orders, count(*) AS all_orders FROM orders WHERE since_launch;
-- Q4
SELECT period, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY period ORDER BY period DESC;
-- Q5
SELECT period, round(100.0*avg(CASE WHEN delivered<=promised THEN 1 ELSE 0 END),2) AS on_time_pct FROM orders WHERE since_launch GROUP BY period ORDER BY period DESC;
-- Q6
WITH cost AS (SELECT o.period, o.city, 0.22*(o.gmv-o.discount)+o.delivery_fee - r.rider_cost_per_order - 7.0 AS cm, o.refund
  FROM orders o JOIN read_csv('cost_rider_by_hour.csv') r ON r.hour=o.hr WHERE o.since_launch),
store AS (SELECT 2300.0*count(*)*(SELECT count(DISTINCT CAST(ts AS DATE)) FROM orders WHERE since_launch) AS night_cost FROM read_csv('stores.csv') WHERE night_enabled)
SELECT period, count(*) AS orders, round((sum(cm) - CASE WHEN period='night' THEN (SELECT night_cost FROM store) ELSE 0 END)/count(*),2) AS cm_per_order,
  round((sum(cm)-sum(refund) - CASE WHEN period='night' THEN (SELECT night_cost FROM store) ELSE 0 END)/count(*),2) AS alt_if_refunds_deducted
FROM cost GROUP BY period ORDER BY period DESC;
-- Q7
WITH nights AS (SELECT count(DISTINCT CAST(ts AS DATE)) n FROM orders WHERE since_launch),
store AS (SELECT city, 2300.0*count(*)*(SELECT n FROM nights) AS night_cost FROM read_csv('stores.csv') WHERE night_enabled GROUP BY city),
var AS (SELECT o.city, count(*) AS orders, sum(0.22*(o.gmv-o.discount)+o.delivery_fee - r.rider_cost_per_order - 7.0) AS cm
  FROM orders o JOIN read_csv('cost_rider_by_hour.csv') r ON r.hour=o.hr WHERE o.since_launch AND o.period='night' GROUP BY o.city)
SELECT city, orders, round((cm-night_cost)/orders,2) AS cm_per_night_order FROM var JOIN store USING(city) ORDER BY cm_per_night_order;
-- Q8
WITH c AS (SELECT customer_id, count(*) n FROM orders WHERE since_launch AND period='night' GROUP BY customer_id)
SELECT round(100.0*count(*) FILTER (WHERE n>=2)/count(*),2) AS repeat_rate_pct, count(*) FILTER (WHERE n>=2) AS repeaters, count(*) AS night_customers FROM c;
-- Q9
SELECT period, round(100.0*sum(refund)/sum(gmv),2) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY period ORDER BY period DESC;
-- Q10
SELECT count(*) - count(DISTINCT (order_id, status='REFUNDED')) AS duplicate_rows,
  count(*) FILTER (WHERE status<>'REFUNDED') - count(DISTINCT order_id) FILTER (WHERE status<>'REFUNDED') AS order_duplicates,
  count(*) FILTER (WHERE status='REFUNDED') - count(DISTINCT order_id) FILTER (WHERE status='REFUNDED') AS refund_duplicates FROM typed;
-- Q11
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12
WITH n AS (SELECT customer_id, count(*) k FROM orders WHERE since_launch AND period='night' GROUP BY customer_id),
g AS (SELECT a.experiment_group, count(*) AS users, sum(coalesce(n.k,0)) AS night_orders, sum(coalesce(n.k,0))*1.0/count(*) AS per_user
  FROM read_csv('experiment_assignment.csv') a LEFT JOIN n USING(customer_id) GROUP BY 1)
SELECT experiment_group, users, night_orders, round(per_user,4) AS night_orders_per_user,
  round(100*(max(per_user) FILTER (WHERE experiment_group='free_delivery') OVER () / max(per_user) FILTER (WHERE experiment_group='control') OVER () - 1),2) AS lift_pct FROM g;
