# GA4 e-commerce analytics - from raw BigQuery events to decisions

End-to-end analytics on the **Google Merchandise Store's GA4 export** in BigQuery
(`bigquery-public-data.ga4_obfuscated_sample_ecommerce`, 2020-11-01 to 2021-01-31: 270,154 users,
360,129 sessions, 5,357 orders). One project, five levels of analysis, and the work of five
roles - **BA, DE, DA, DS, BE** - brought together by the analyst in a 10-page Power BI report.
Every number below is generated from [`results/metrics.json`](results/metrics.json); nothing is typed by hand.

![Power BI - Overview](figures/powerbi_01_overview.png)

## In 30 seconds

- **What happened (L1):** $337,264 revenue from 5,357 orders; conversion 1.35%, AOV $66.46.
  The holiday peak raised revenue per day by **+103%** - and
  **53% of that lift came from conversion rate**, 44% from traffic.
- **Why (L2):** only 17% of item viewers add to cart; returning sessions convert
  3.1% vs 0.7% for new; mobile and desktop do not differ in practice
  (+0.08 pp).
- **Three tracking flaws found and handled (DE):** revenue stops being recorded on 2021-01-26; the store's own domains
  count as referral and take **32% of revenue**; 26% of sessions carry no source.
- **What will happen (L3):** a purchase-propensity model reaches **89% of next-fortnight buyers by contacting 20%
  of active users** (a hand-written rule: 77%); next 14 days ~567 orders (80% band 295-1,053).
- **Who and what drives it (L4):** with self-referral fixed, Organic Search earns 42% of first orders
  (Markov: 41%); 2.7% of engaged visitors ("Shoppers") bring 70% of revenue.
- **What to do (L5):** five ranked actions, each sized from observed data and paired with a test design - e.g. every +1 pp of
  cart-to-purchase is worth about **$8,337 a quarter**.

## Roles in this project

| Role | Deliverable | Where |
|---|---|---|
| **BA** | Stakeholders, questions per analysis level, KPI definitions, scope (no ROAS without cost data) | [docs/01_business_requirements.md](docs/01_business_requirements.md) |
| **DE** | BigQuery ELT (staging -> intermediate -> marts), dry-run cost guard, 15 data tests (12 pass, 3 documented warnings, 0 fail) | [sql/](sql/), [src/ga4shop/pipeline.py](src/ga4shop/pipeline.py), [docs/02_data_model.md](docs/02_data_model.md) |
| **DA** | Descriptive and diagnostic analysis with confidence intervals and tests; the Power BI report | [src/ga4shop/analysis.py](src/ga4shop/analysis.py), [powerbi/](powerbi/) |
| **DS** | Propensity model, forecast, Markov attribution, RFM + k-means, basket rules, model card | [src/ga4shop/models/](src/ga4shop/models/), [docs/03_model_card.md](docs/03_model_card.md) |
| **BE** | FastAPI service that scores users with the trained model, with input validation and tests | [api/main.py](api/main.py) |

```
BigQuery public GA4 export (3.6 GB, 4.3 M events)
   |  sql/01-06  staging -> intermediate -> marts      (cost guard: dry-run, per-query and monthly caps)
   |  sql/tests  15 data tests                          (error = stop, warn = report)
   v
data/marts/*.parquet  ->  python -m ga4shop  ->  results/metrics.json + results/tables/*.csv
                                                    |                 |
                                    models/propensity_model.joblib    powerbi/ (TMDL model + PBIR report)
                                                    |
                                               api/ (FastAPI)
```
Total BigQuery bytes billed for the whole build: **10.6 GB** (free tier: 1 TB/month).

## Level 1-2 - what happened, and why (DA)

![Holiday season](figures/powerbi_02_holiday_season.png)

Peak conversion was 1.85% vs 1.28% pre-peak (+44%, 95% CI +0.46 to +0.68 pp): the holiday brought better-intent visitors, not just more. After the Dec 20 shipping cut-off conversion fell to 0.91% and AOV to $60.

| | |
|---|---|
| ![Funnel](figures/powerbi_05_funnel.png) | ![Channels](figures/powerbi_03_channels.png) |

- **Funnel:** Only 17% of item viewers add to cart - the weakest step. Returning sessions convert 3.1% vs 0.7% for new (4.6x). Mobile and desktop differ by +0.08 pp: no device problem. 52% of purchase sessions have no tracked checkout - funnel rates are lower bounds.
- **Channels:** The store's own domains, counted as referral, take 32% of revenue on 16% of sessions. 26% of sessions carry no source at all and produced 1 purchase session. Channel decisions need both fixed first.
- **Customers:** Shoppers are 2.7% of engaged visitors and bring 70% of revenue. Only 7.5% of buyers ordered on two different days, and 4.3% of new visitors return the next week. 'At risk' buyers (580) hold 23% of revenue.

## Level 3 - what will happen (DS)

![Purchase propensity](figures/powerbi_08_purchase_propensity.png)

| Model (January test weeks, never seen in training) | ROC-AUC | PR-AUC | Buyers in top 10% | Buyers in top 20% |
|---|---|---|---|---|
| Rule (no model) | 0.838 | 0.016 | 75% | 77% |
| Logistic regression | 0.908 | 0.023 | 75% | 86% |
| **Gradient boosting** | **0.913** | **0.024** | 74% | **89%** |

On January weeks the model never saw, the top 10% of scores held 74% of next-14-day buyers (7.4x random) - the same as a hand-written rule (75%). The model earns its keep lower down: top 20% = 89% of buyers vs 77%. Use scores to rank; they run high in January. Time-based split (438,845 training and 260,261 test user-snapshots), leakage test in
[tests/](tests/test_methods.py), limits and monitoring in the [model card](docs/03_model_card.md).

**Forecast.** Next 14 days: about 567 orders (80% band 295-1,053), about $34,276 at the recent $60 AOV. Holt-Winters beat the seasonal naive only slightly (WAPE 42% vs 44%) on post-holiday weeks: plan with the band, not the line.

![Forecast](figures/powerbi_09_forecast.png)

## Level 4 - who and what drives it (DS)

![Attribution](figures/powerbi_04_attribution.png)

- **Attribution:** With self-referral re-labelled, last click gives Organic Search 42% of first orders and the Markov model 41%; Direct moves from 18% to 19%. 53% of buyers used more than one session. The Markov chain is solved exactly (absorbing-chain linear algebra), and its
  removal effects are checked against a hand-worked example in the tests.
- **Segments:** RFM puts 580 buyers in *At risk (spent well)* (23% of revenue) and
  1,342 in *Recent first-timers*; k-means (k = 4 by silhouette) separates Shoppers, Returning browsers, Searchers and One-page visitors.
- **Basket:** Apparel is 47% of revenue; 286 of 963 products make 80%. 58% of orders have 2+ items, but 72% of frequent pairs are colour or city variants of one product; 11 genuine cross-sell pairs remain. Strongest genuine pair: *YouTube Icon Tee Charcoal* -> *YouTube Twill Sandwich Cap Black* (lift 10.7).

| | |
|---|---|
| ![Customers](figures/powerbi_07_customers.png) | ![Products and basket](figures/powerbi_06_products_and_basket.png) |

## Level 5 - what to do, and what it is worth (BA / DA)

| # | Action | Evidence | Value | How to test it |
|---|---|---|---|---|
| 1 | **Fix referral exclusions and missing session sources** | Internal referral takes 32% of revenue as tracked; 26% of sessions have no source | Re-labelled, Organic Search gets 42% of first orders (vs 35% as tracked): budget decisions use the right channel credit | Add the store domains to the GA4 unwanted-referral list; re-run the data tests a week later |
| 2 | **Cart-recovery journey (reminder within 24 h of an abandoned cart)** | 12,545 users added to cart; only 21% bought within 7 days | Each +1 pp of cart-to-purchase = 125 more buyers, about $8,337 per quarter at AOV $66 | A/B with holdout: 6,777 cart users per arm to detect +2 pp (~14 weeks at 955 cart users/week); 4 weeks detects +3.8 pp |
| 3 | **Score active users weekly; remarket to the top 20% only** | Top 10% of scores held 74% of next-14-day buyers (lift 7.4x); top 20% held 89% vs 77% for the rule | Contact 17,625 users instead of 88,126 and still reach about 89% of buyers: fewer messages, less discount leakage | Random 10% holdout inside the targeted group to measure incremental orders, not just orders |
| 4 | **Post-purchase programme for first-time buyers (cross-sell from basket rules)** | Returning sessions convert 3.1% vs 0.7% for new; only 7.5% of buyers ordered on two different days | Each +1 pp of repeat rate = 44 more orders, about $2,929 at AOV $66 | Cohort test: half of next month's first-time buyers get the programme; compare 60-day repeat rate |
| 5 | **Plan the next peak around conversion, not only traffic** | Peak revenue/day was +103% vs pre-peak; 53% of the lift came from conversion rate, 44% from traffic | Peak week starts 2020-12-07 ($59,100); revenue falls fast after the shipping cut-off | Track conversion rate weekly against this season's curve from November |

Values come from observed data only. Where the effect of an action is unknown (a campaign's uplift), the value is
given **per percentage point** with the sample size needed to measure it - never an invented uplift.

## Power BI report

10 pages ([`powerbi/GA4Shop.pbip`](powerbi/GA4Shop.pbip), PDF: [`reports/GA4Shop_PowerBI_report.pdf`](reports/GA4Shop_PowerBI_report.pdf)), one per
question, each page's kicker naming the analysis level and the role whose output it shows. Built from the approved
spec in [`_brief/report-spec.md`](_brief/report-spec.md) by generators (TMDL model and PBIR pages), opened and checked in
Power BI Desktop. Every sentence on the pages is generated from `metrics.json`
([`powerbi/tools/insights.json`](powerbi/tools/insights.json)), and a DAX reconciliation query
([`powerbi/tools/reconciliation_query.dax`](powerbi/tools/reconciliation_query.dax)) checks the model against the pipeline: **14/14 pass**.

![Data quality](figures/powerbi_10_data_quality.png)

## Scoring API (BE)

```powershell
uvicorn api.main:app --reload          # http://127.0.0.1:8000/docs
```
`POST /score` takes up to 10,000 users' 28-day activity and returns probability, decile and action
(`remarket` for deciles 1-2, `cart reminder` for recent carts, else `no action`); `GET /model` returns the model card
summary. Inputs are validated (types, ranges, device values, batch size); see [tests/test_api.py](tests/test_api.py).

## Reproduce

```powershell
pip install -r requirements.txt
pip install -e .
gcloud auth login                      # or application-default login; no key file is stored
python -m ga4shop.pipeline             # BigQuery build + data tests + marts (set project_id in config/config.yaml)
python -m ga4shop                      # all five levels -> results/, models/
python -m ga4shop.powerbi_export       # Power BI tables, insight text, reconciliation query
python -m ga4shop.report               # this README
pytest -q
```
The five BigQuery marts are committed as a snapshot ([`data/marts/`](data/marts/), 34 MB), so `python -m ga4shop` re-runs every
analysis level without a Google Cloud account; CI does exactly that and checks the numbers still match `results/metrics.json`.

## Limitations

- Revenue is not recorded from 2021-01-26 (82% of later orders show $0): revenue metrics stop on 2021-01-25.
- Self-referral: the store's own domains appear as referral (32% of revenue).
- 26% of sessions carry no source/medium.
- 52% of purchase sessions have no tracked checkout event: funnel rates are lower bounds.
- Google obfuscates this sample (values replaced by <Other> / (data deleted), revenue altered): results describe the sample, not Google's business.
- No marketing cost in the export: attribution gives revenue credit, not ROAS.
- Three months and one holiday season: no lifetime value, short forecast horizon.
