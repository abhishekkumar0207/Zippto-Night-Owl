CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('orders.csv', header=true, all_varchar=true);
-- IST: legacy_pos rows are UTC (suffix Z), app rows are already IST
CREATE OR REPLACE TABLE typed AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, customer_id, store_id,
  CASE lower(trim(city)) WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai' WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city,
  CASE WHEN created_at LIKE '%Z' THEN strptime(created_at,'%Y-%m-%dT%H:%M:%SZ') + INTERVAL '330 minutes'
       ELSE strptime(created_at,'%Y-%m-%d %H:%M:%S') END AS ts,
  status, CAST(gmv AS DECIMAL(12,2)) gmv, CAST(discount AS DECIMAL(12,2)) discount, CAST(delivery_fee AS DECIMAL(12,2)) delivery_fee,
  CAST(promised_minutes AS DOUBLE) promised, TRY_CAST(delivered_minutes AS DOUBLE) delivered, lower(is_test)='true' AS is_test
FROM raw;
-- one row per order per row type (order or refund)
CREATE OR REPLACE TABLE dedup AS SELECT * FROM typed WHERE NOT is_test
QUALIFY row_number() OVER (PARTITION BY order_id, status='REFUNDED' ORDER BY ts)=1;
CREATE OR REPLACE TABLE refunds AS SELECT order_id, -gmv AS refund FROM dedup WHERE status='REFUNDED';
CREATE OR REPLACE TABLE orders AS
SELECT d.*, coalesce(r.refund,0) AS refund, hour(ts) AS hr,
  CASE WHEN hour(ts)<4 THEN 'night' ELSE 'day' END AS period, ts>=TIMESTAMP '2026-09-28' AS since_launch
FROM dedup d LEFT JOIN refunds r USING(order_id) WHERE d.status='DELIVERED';
