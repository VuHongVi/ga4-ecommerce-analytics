-- stg_order_items: one row per item line of a kept order (see int_orders for the dedup rule).
-- Grain: order x item. Only the first purchase event of each order contributes items.
CREATE OR REPLACE TABLE `{{dataset}}.stg_order_items` AS
WITH purchases AS (
  SELECT
    user_pseudo_id,
    event_timestamp,
    ecommerce.transaction_id AS raw_transaction_id,
    items,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS ga_session_id
  FROM `{{source_table}}`
  WHERE event_name = 'purchase'
),
keyed AS (
  SELECT
    *,
    -- '(not set)' / NULL transaction ids cannot be deduplicated: each such event is its own order
    IF(raw_transaction_id IS NULL OR raw_transaction_id = '(not set)',
       CONCAT('ns-', user_pseudo_id, '-', CAST(event_timestamp AS STRING)),
       raw_transaction_id) AS order_id,
    ROW_NUMBER() OVER (PARTITION BY IF(raw_transaction_id IS NULL OR raw_transaction_id = '(not set)',
                                       CONCAT('ns-', user_pseudo_id, '-', CAST(event_timestamp AS STRING)),
                                       raw_transaction_id)
                       ORDER BY event_timestamp) AS rn
  FROM purchases
)
SELECT
  k.order_id,
  k.user_pseudo_id,
  CONCAT(k.user_pseudo_id, '-', CAST(k.ga_session_id AS STRING)) AS session_key,
  i.item_id,
  i.item_name,
  NULLIF(i.item_category, '') AS item_category,
  i.price_in_usd             AS price_usd,
  i.quantity,
  i.item_revenue_in_usd      AS item_revenue_usd
FROM keyed AS k, UNNEST(k.items) AS i
WHERE k.rn = 1;
