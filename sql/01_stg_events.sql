-- stg_events: one row per raw GA4 event, nested params flattened into typed columns.
-- Grain: event. Source: GA4 obfuscated sample export (2020-11-01 .. 2021-01-31).
-- Only columns used downstream are selected, so the single full scan of the raw export stays cheap.
CREATE OR REPLACE TABLE `{{dataset}}.stg_events`
-- no PARTITION BY: Sandbox partitions expire after 60 days, and this data is from 2020
CLUSTER BY user_pseudo_id, event_name
AS
WITH src AS (
  SELECT
    PARSE_DATE('%Y%m%d', event_date) AS event_date,
    TIMESTAMP_MICROS(event_timestamp) AS event_ts,
    event_timestamp,
    event_name,
    user_pseudo_id,
    (SELECT value.int_value    FROM UNNEST(event_params) WHERE key = 'ga_session_id')       AS ga_session_id,
    (SELECT value.int_value    FROM UNNEST(event_params) WHERE key = 'ga_session_number')   AS ga_session_number,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'page_location')       AS page_location,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'page_title')          AS page_title,
    (SELECT value.int_value    FROM UNNEST(event_params) WHERE key = 'entrances')           AS entrances,
    -- session_engaged arrives as a string '1' on most events and as an int on some
    COALESCE(SAFE_CAST((SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'session_engaged') AS INT64),
             (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'session_engaged'))  AS session_engaged,
    (SELECT value.int_value    FROM UNNEST(event_params) WHERE key = 'engagement_time_msec') AS engagement_time_msec,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'source')              AS source,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'medium')              AS medium,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'campaign')            AS campaign,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'search_term')         AS search_term,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'payment_type')        AS payment_type,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'shipping_tier')       AS shipping_tier,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'coupon')              AS coupon,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'promotion_name')      AS promotion_name,
    traffic_source.source  AS user_first_source,
    traffic_source.medium  AS user_first_medium,
    device.category         AS device_category,
    device.operating_system AS device_os,
    device.web_info.browser AS browser,
    geo.country             AS country,
    ecommerce.transaction_id,
    ecommerce.purchase_revenue_in_usd,
    ecommerce.tax_value_in_usd,
    ecommerce.shipping_value_in_usd,
    ecommerce.total_item_quantity,
    ARRAY_LENGTH(items)     AS n_items
  FROM `{{source_table}}`
)
SELECT
  *,
  CONCAT(user_pseudo_id, '-', CAST(ga_session_id AS STRING)) AS session_key
FROM src;
