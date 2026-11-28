-- mart_daily_kpis: one row per day - the KPI tree at daily grain.
CREATE OR REPLACE TABLE `{{dataset}}.mart_daily_kpis` AS
SELECT
  session_date                                  AS date,
  COUNT(DISTINCT user_pseudo_id)                AS users,
  COUNT(DISTINCT IF(is_new_user, user_pseudo_id, NULL)) AS new_users,
  COUNT(*)                                      AS sessions,
  SUM(is_engaged)                               AS engaged_sessions,
  COUNTIF(f_view_item)                          AS s_view_item,
  COUNTIF(f_add_to_cart)                        AS s_add_to_cart,
  COUNTIF(f_begin_checkout)                     AS s_begin_checkout,
  COUNTIF(f_purchase)                           AS s_purchase,
  SUM(orders)                                   AS orders,
  SUM(revenue_usd)                              AS revenue_usd
FROM `{{dataset}}.int_sessions`
GROUP BY 1;
