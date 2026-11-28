-- int_sessions: one row per session (user_pseudo_id + ga_session_id).
-- Session channel = first non-empty source/medium seen in the session, mapped to a channel group.
-- Funnel steps are ORDERED: a step counts only if it happens after the previous step in the same session.
CREATE OR REPLACE TABLE `{{dataset}}.int_sessions`
-- no PARTITION BY (Sandbox partition expiry), clustered instead
CLUSTER BY channel_group, device_category
AS
WITH ev AS (
  SELECT * FROM `{{dataset}}.stg_events` WHERE ga_session_id IS NOT NULL
),
first_touch AS (
  SELECT session_key,
         ARRAY_AGG(STRUCT(source, medium, campaign) IGNORE NULLS ORDER BY event_timestamp LIMIT 1)[SAFE_OFFSET(0)] AS t
  FROM ev
  WHERE source IS NOT NULL OR medium IS NOT NULL
  GROUP BY session_key
),
landing AS (
  SELECT session_key,
         ARRAY_AGG(page_location IGNORE NULLS ORDER BY event_timestamp LIMIT 1)[SAFE_OFFSET(0)] AS landing_page
  FROM ev
  WHERE event_name = 'page_view'
  GROUP BY session_key
),
agg AS (
  SELECT
    session_key,
    ANY_VALUE(user_pseudo_id)                      AS user_pseudo_id,
    MIN(event_date)                                AS session_date,
    MIN(event_ts)                                  AS session_start_ts,
    MAX(event_ts)                                  AS session_end_ts,
    MAX(ga_session_number)                         AS session_number,
    ANY_VALUE(device_category)                     AS device_category,
    ANY_VALUE(device_os)                           AS device_os,
    ANY_VALUE(browser)                             AS browser,
    ANY_VALUE(country)                             AS country,
    MAX(IFNULL(session_engaged, 0))                AS is_engaged,
    COUNTIF(event_name = 'page_view')              AS page_views,
    SUM(IFNULL(engagement_time_msec, 0)) / 1000    AS engagement_sec,
    COUNT(*)                                       AS events,
    COUNTIF(event_name = 'view_search_results')    AS searches,
    COUNTIF(event_name = 'view_promotion')         AS promo_views,
    COUNTIF(event_name = 'select_promotion')       AS promo_clicks,
    COUNTIF(event_name = 'view_item')              AS item_views,
    COUNTIF(event_name = 'add_to_cart')            AS add_to_carts,
    MIN(IF(event_name = 'view_item',         event_timestamp, NULL)) AS t_view_item,
    MIN(IF(event_name = 'add_to_cart',       event_timestamp, NULL)) AS t_add_to_cart,
    MIN(IF(event_name = 'begin_checkout',    event_timestamp, NULL)) AS t_begin_checkout,
    MIN(IF(event_name = 'add_shipping_info', event_timestamp, NULL)) AS t_add_shipping_info,
    MIN(IF(event_name = 'add_payment_info',  event_timestamp, NULL)) AS t_add_payment_info,
    MIN(IF(event_name = 'purchase',          event_timestamp, NULL)) AS t_purchase
  FROM ev
  GROUP BY session_key
),
orders AS (
  SELECT session_key, COUNT(*) AS orders, SUM(revenue_usd) AS revenue_usd
  FROM `{{dataset}}.int_orders`
  GROUP BY session_key
)
SELECT
  a.* EXCEPT (t_view_item, t_add_to_cart, t_begin_checkout, t_add_shipping_info, t_add_payment_info, t_purchase),
  a.session_number = 1 AS is_new_user,
  f.t.source   AS source,
  f.t.medium   AS medium,
  f.t.campaign AS campaign,
  CASE
    WHEN f.t.source IS NULL AND f.t.medium IS NULL                         THEN 'Unassigned'
    WHEN f.t.source = '(data deleted)' OR f.t.medium = '(data deleted)'    THEN 'Unknown (obfuscated)'
    WHEN f.t.source = '(direct)' AND f.t.medium IN ('(none)', '(not set)') THEN 'Direct'
    WHEN f.t.medium = 'organic'                                            THEN 'Organic Search'
    WHEN REGEXP_CONTAINS(f.t.medium, r'^(cpc|ppc|paid.*)$')                THEN 'Paid Search'
    WHEN f.t.medium = 'affiliate'                                          THEN 'Affiliates'
    WHEN f.t.medium = 'referral'                                           THEN 'Referral'
    WHEN f.t.medium = 'email'                                              THEN 'Email'
    WHEN f.t.medium = '<Other>'                                            THEN 'Unknown (obfuscated)'
    ELSE 'Other'
  END AS channel_group,
  l.landing_page,
  -- ordered funnel flags
  a.t_view_item IS NOT NULL AS f_view_item,
  a.t_view_item IS NOT NULL AND a.t_add_to_cart > a.t_view_item AS f_add_to_cart,
  a.t_view_item IS NOT NULL AND a.t_add_to_cart > a.t_view_item AND a.t_begin_checkout > a.t_add_to_cart AS f_begin_checkout,
  a.t_view_item IS NOT NULL AND a.t_add_to_cart > a.t_view_item AND a.t_begin_checkout > a.t_add_to_cart
    AND a.t_add_shipping_info > a.t_begin_checkout AS f_add_shipping_info,
  a.t_view_item IS NOT NULL AND a.t_add_to_cart > a.t_view_item AND a.t_begin_checkout > a.t_add_to_cart
    AND a.t_add_shipping_info > a.t_begin_checkout AND a.t_add_payment_info > a.t_add_shipping_info AS f_add_payment_info,
  a.t_purchase IS NOT NULL AS f_purchase,
  IFNULL(o.orders, 0)       AS orders,
  IFNULL(o.revenue_usd, 0)  AS revenue_usd
FROM agg a
LEFT JOIN first_touch f USING (session_key)
LEFT JOIN landing l USING (session_key)
LEFT JOIN orders o USING (session_key);
