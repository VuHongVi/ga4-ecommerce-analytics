-- int_orders: one row per order.
-- Dedup rule: GA4 can fire `purchase` more than once for the same transaction (page reloads).
-- Keep the first event per transaction_id. Events whose transaction_id is NULL or '(not set)'
-- cannot be matched to each other, so each is kept as its own order (flagged has_transaction_id = FALSE).
CREATE OR REPLACE TABLE `{{dataset}}.int_orders` AS
WITH p AS (
  SELECT
    *,
    (transaction_id IS NOT NULL AND transaction_id != '(not set)') AS has_transaction_id,
    IF(transaction_id IS NULL OR transaction_id = '(not set)',
       CONCAT('ns-', user_pseudo_id, '-', CAST(event_timestamp AS STRING)),
       transaction_id) AS order_id
  FROM `{{dataset}}.stg_events`
  WHERE event_name = 'purchase'
),
ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_timestamp) AS rn,
            COUNT(*) OVER (PARTITION BY order_id) AS purchase_events
  FROM p
)
SELECT
  order_id,
  has_transaction_id,
  purchase_events,
  user_pseudo_id,
  session_key,
  event_date      AS order_date,
  event_ts        AS order_ts,
  purchase_revenue_in_usd AS revenue_usd,
  tax_value_in_usd        AS tax_usd,
  shipping_value_in_usd   AS shipping_usd,
  total_item_quantity     AS units,
  payment_type,
  shipping_tier,
  coupon,
  device_category,
  country
FROM ranked
WHERE rn = 1;
