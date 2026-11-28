# Data model and pipeline (DE)

```
bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*      (raw GA4 export, 4.3 M events, 3.6 GB)
        |  01_stg_events        flatten event_params / device / geo / ecommerce   (1 row per event)
        |  02_stg_order_items   UNNEST(items) of kept orders                       (1 row per order line)
        v
  03_int_orders      dedup purchase events -> orders                               (1 row per order)
  04_int_sessions    sessionise, first-touch channel, landing page, ordered funnel (1 row per session)
        v
  05_mart_user_daily feature base for the propensity model                        (1 row per user-day)
  06_mart_daily_kpis KPI tree at daily grain                                       (1 row per day)
        v
  sql/tests/data_tests.sql   15 tests (error = stop the pipeline, warn = report)
        v
  data/marts/*.parquet  (committed snapshot, 34 MB)  ->  python -m ga4shop  ->  results/  ->  Power BI
```

Run: `python -m ga4shop.pipeline` (build + test + download), then `python -m ga4shop`.

## Design decisions

| Decision | Why |
|---|---|
| One full scan of the raw export (`stg_events`), everything downstream reads the staged table | The raw table is 3.6 GB of nested data; selecting only needed columns once keeps every later query cheap |
| No `PARTITION BY` on dates | BigQuery Sandbox expires partitions older than 60 days - a date-partitioned table of 2020 data is empty on creation. Tables are clustered instead |
| Mandatory dry-run cost guard (`src/ga4shop/bq.py`) | Every statement is estimated first and blocked above 6 GB per query or 200 GB per month; actual bytes are logged to `results/query_cost_log.csv` |
| Order = first `purchase` event per `transaction_id` | GA4 re-fires purchase on reloads: 335 duplicate events are dropped |
| `(not set)` / NULL `transaction_id` kept, one order per event | 906 orders ($31.8k) have no real id; dropping them would understate revenue, merging them would be guesswork |
| Session channel = first non-empty source/medium in the session | Matches GA4's session-scoped attribution; `traffic_source` in the export is user-level first touch only |
| Ordered funnel flags in SQL | A step counts only after the previous step in the same session, so the funnel is monotonic by construction |
| Credentials: ADC, else a short-lived `gcloud` token | No service-account key is ever written to disk or the repo |

## Data tests (`results/data_quality.csv`)

| Test | Severity | What it protects |
|---|---|---|
| stg_events keeps every raw event | error | Flattening must not drop or duplicate rows |
| session_key / order_id unique | error | Grain of the two core tables |
| Order count and revenue match an independent re-derivation from the raw export | error | The dedup rule is implemented twice and must agree to the cent |
| Session revenue = order revenue; marts add up to `int_sessions` | error | Nothing is lost between layers |
| Ordered funnel monotonic; dates inside the window | error | Logic and boundaries |
| Orders without a session, without a transaction id; duplicate purchase events; unassigned sessions; item vs order revenue | warn | Known export flaws, reported with their size |

## Known data flaws handled downstream (`src/ga4shop/data.py`)

1. **Revenue stops on 2021-01-26** - most orders after that have $0 and no units. Orders are counted to
   2021-01-31; every revenue metric uses the window ending 2021-01-25.
2. **Self-referral** - the store's own domains appear as referral sources. They are split into
   `Internal referral` and, for attribution, re-labelled with the user's previous real channel.
3. **26% of sessions carry no source** (`Unassigned`) and almost never convert. Kept in totals, shown apart.
4. **Half of purchase sessions have no tracked cart or checkout event** - the sample is obfuscated. The
   session funnel therefore ends at "purchase after checkout", and the cart analysis uses a user-level
   7-day window instead.
