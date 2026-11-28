-- mart_user_daily: one row per user per active day - the feature base for the propensity model.
-- Grain: user x date (only days with activity).
CREATE OR REPLACE TABLE `{{dataset}}.mart_user_daily`
CLUSTER BY user_pseudo_id
AS
SELECT
  user_pseudo_id,
  session_date                       AS activity_date,
  COUNT(*)                           AS sessions,
  SUM(is_engaged)                    AS engaged_sessions,
  SUM(page_views)                    AS page_views,
  SUM(engagement_sec)                AS engagement_sec,
  SUM(item_views)                    AS item_views,
  SUM(add_to_carts)                  AS add_to_carts,
  COUNTIF(f_begin_checkout)          AS checkout_sessions,
  SUM(searches)                      AS searches,
  SUM(promo_clicks)                  AS promo_clicks,
  SUM(orders)                        AS orders,
  SUM(revenue_usd)                   AS revenue_usd,
  ANY_VALUE(device_category)         AS device_category,
  ANY_VALUE(country)                 AS country,
  -- channel of the first session of the day
  ARRAY_AGG(channel_group ORDER BY session_start_ts LIMIT 1)[OFFSET(0)] AS channel_group
FROM `{{dataset}}.int_sessions`
GROUP BY 1, 2;
