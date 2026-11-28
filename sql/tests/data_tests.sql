-- Data-quality tests. Each row: test name, severity, failing rows (0 = pass), and a detail value.
-- 'error' tests stop the pipeline; 'warn' tests are reported in results/data_quality.csv.
WITH
raw_counts AS (
  SELECT COUNT(*) AS n FROM `{{source_table}}`
),
raw_orders AS (   -- independent re-derivation of the order dedup rule, straight from the raw export
  SELECT SUM(revenue) AS revenue, COUNT(*) AS orders FROM (
    SELECT
      IF(ecommerce.transaction_id IS NULL OR ecommerce.transaction_id = '(not set)',
         CONCAT('ns-', user_pseudo_id, '-', CAST(event_timestamp AS STRING)), ecommerce.transaction_id) AS k,
      ARRAY_AGG(ecommerce.purchase_revenue_in_usd ORDER BY event_timestamp LIMIT 1)[OFFSET(0)] AS revenue
    FROM `{{source_table}}` WHERE event_name = 'purchase' GROUP BY k)
),
model_orders AS (SELECT SUM(revenue_usd) AS revenue, COUNT(*) AS orders FROM `{{dataset}}.int_orders`),
item_rev AS (SELECT SUM(item_revenue_usd) AS revenue FROM `{{dataset}}.stg_order_items`)
SELECT 'stg_events keeps every raw event' AS test, 'error' AS severity,
       ABS((SELECT COUNT(*) FROM `{{dataset}}.stg_events`) - (SELECT n FROM raw_counts)) AS failures,
       CAST((SELECT n FROM raw_counts) AS STRING) AS detail
UNION ALL
SELECT 'session_key is unique in int_sessions', 'error',
       COUNT(*) - COUNT(DISTINCT session_key), CAST(COUNT(*) AS STRING)
FROM `{{dataset}}.int_sessions`
UNION ALL
SELECT 'order_id is unique in int_orders', 'error',
       COUNT(*) - COUNT(DISTINCT order_id), CAST(COUNT(*) AS STRING)
FROM `{{dataset}}.int_orders`
UNION ALL
SELECT 'order count matches independent dedup of raw purchases', 'error',
       ABS((SELECT orders FROM model_orders) - (SELECT orders FROM raw_orders)),
       CAST((SELECT orders FROM raw_orders) AS STRING)
UNION ALL
SELECT 'order revenue matches independent dedup of raw purchases (cents)', 'error',
       CAST(ROUND(ABS((SELECT revenue FROM model_orders) - (SELECT revenue FROM raw_orders)) * 100) AS INT64),
       CAST((SELECT revenue FROM raw_orders) AS STRING)
UNION ALL
SELECT 'every order belongs to a modelled session', 'warn',
       COUNTIF(s.session_key IS NULL), CAST(ROUND(SUM(IF(s.session_key IS NULL, o.revenue_usd, 0)), 2) AS STRING)
FROM `{{dataset}}.int_orders` o LEFT JOIN `{{dataset}}.int_sessions` s USING (session_key)
UNION ALL
SELECT 'session revenue equals order revenue (cents)', 'error',
       CAST(ROUND(ABS((SELECT SUM(revenue_usd) FROM `{{dataset}}.int_sessions`)
         - (SELECT SUM(o.revenue_usd) FROM `{{dataset}}.int_orders` o JOIN `{{dataset}}.int_sessions` s USING (session_key))) * 100) AS INT64),
       ''
UNION ALL
SELECT 'ordered funnel: checkout implies add_to_cart implies view_item', 'error',
       COUNTIF((f_begin_checkout AND NOT f_add_to_cart) OR (f_add_to_cart AND NOT f_view_item)), ''
FROM `{{dataset}}.int_sessions`
UNION ALL
SELECT 'session dates inside the export window', 'error',
       COUNTIF(session_date NOT BETWEEN '2020-11-01' AND '2021-01-31'), ''
FROM `{{dataset}}.int_sessions`
UNION ALL
SELECT 'daily mart sessions add up to int_sessions', 'error',
       ABS((SELECT SUM(sessions) FROM `{{dataset}}.mart_daily_kpis`) - (SELECT COUNT(*) FROM `{{dataset}}.int_sessions`)), ''
UNION ALL
SELECT 'user-daily mart orders add up to session orders', 'error',
       ABS((SELECT SUM(orders) FROM `{{dataset}}.mart_user_daily`) - (SELECT SUM(orders) FROM `{{dataset}}.int_sessions`)), ''
UNION ALL
SELECT 'item revenue vs order revenue (obfuscation check, ratio x1000)', 'warn',
       0, CAST(ROUND((SELECT revenue FROM item_rev) / (SELECT revenue FROM model_orders) * 1000) AS STRING)
UNION ALL
SELECT 'purchase events dropped as duplicates', 'warn',
       (SELECT COUNTIF(event_name = 'purchase') FROM `{{dataset}}.stg_events`) - (SELECT COUNT(*) FROM `{{dataset}}.int_orders`), ''
UNION ALL
SELECT 'orders without a real transaction_id', 'warn',
       COUNTIF(NOT has_transaction_id), CAST(ROUND(SUM(IF(has_transaction_id, 0, revenue_usd)), 2) AS STRING)
FROM `{{dataset}}.int_orders`
UNION ALL
SELECT 'sessions with no source/medium (Unassigned)', 'warn',
       COUNTIF(channel_group = 'Unassigned'), CAST(COUNT(*) AS STRING)
FROM `{{dataset}}.int_sessions`
