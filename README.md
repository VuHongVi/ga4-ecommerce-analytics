# Why did the holidays sell more, and who buys next?

[![ci](https://github.com/VuHongVi/ga4-ecommerce-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/VuHongVi/ga4-ecommerce-analytics/actions/workflows/ci.yml)

Google publishes three months of web tracking from its Merchandise Store: 270,154 users, 360,129 sessions and 5,357 orders. This project explains the holiday peak, finds what is broken in the tracking, and ranks what the store should do next.

**BigQuery SQL** · **Python** (pandas, scikit-learn) · **Power BI** (10 pages, PBIP, DAX) · **GitHub Actions**

![Overview page of the Power BI report](figures/powerbi_01_overview.png)

## In 30 seconds

| | |
|---|---|
| **Question** | What doubled revenue in the holidays, and which visitors are worth contacting afterwards? |
| **Answer** | Revenue per day rose 103%. 53% of the rise came from conversion and 44% from traffic, so prepare the offer and the checkout as well as the ads. |
| **What to do** | Fix the tracking first. Then remind people within 24 hours of an abandoned cart, and remarket to the top 20% of users by score. |
| **What the model adds** | The top 20% hold 89% of the buyers of the next two weeks. A hand-written rule finds 77%. At the top 10% the rule is as good as the model. |
| **What is broken** | Revenue stops being recorded on 26 January 2021. The store's own domains are counted as referral and take 32% of revenue. 26% of sessions have no source. |
| **What it cannot say** | There is no ad cost in the data, so no return on ad spend. Google altered the values, so this describes the sample and not Google's business. |

## Executive summary

**The peak.** Peak conversion was 1.85% vs 1.28% pre-peak (+44%, 95% CI +0.46 to +0.68 pp): the holiday brought better-intent visitors, not just more. After the Dec 20 shipping cut-off conversion fell to 0.91% and AOV to $60.

![Holiday season page](figures/powerbi_02_holiday_season.png)

**Where visitors are lost.** Only 17% of item viewers add to cart - the weakest step. Returning sessions convert 3.1% vs 0.7% for new (4.6x). Mobile and desktop differ by +0.08 pp: no device problem. 52% of purchase sessions have no tracked checkout - funnel rates are lower bounds.

**Which channels to trust.** The store's own domains, counted as referral, take 32% of revenue on 16% of sessions. 26% of sessions carry no source at all and produced 1 purchase session. Channel decisions need both fixed first.

| Funnel | Channels |
|---|---|
| ![Funnel page](figures/powerbi_05_funnel.png) | ![Channels page](figures/powerbi_03_channels.png) |

### Five recommendations

| # | Action | Evidence | Value | How to test it |
|---|---|---|---|---|
| 1 | **Fix referral exclusions and missing session sources** | Internal referral takes 32% of revenue as tracked; 26% of sessions have no source | Re-labelled, Organic Search gets 42% of first orders (vs 35% as tracked): budget decisions use the right channel credit | Add the store domains to the GA4 unwanted-referral list; re-run the data tests a week later |
| 2 | **Cart-recovery journey (reminder within 24 h of an abandoned cart)** | 12,545 users added to cart; only 21% bought within 7 days | Each +1 pp of cart-to-purchase = 125 more buyers, about $8,337 per quarter at AOV $66 | A/B with holdout: 6,777 cart users per arm to detect +2 pp (~14 weeks at 955 cart users/week); 4 weeks detects +3.8 pp |
| 3 | **Score active users weekly; remarket to the top 20% only** | Top 10% of scores held 74% of next-14-day buyers (lift 7.4x); top 20% held 89% vs 77% for the rule | Contact 17,625 users instead of 88,126 and still reach about 89% of buyers: fewer messages, less discount leakage | Random 10% holdout inside the targeted group to measure incremental orders, not just orders |
| 4 | **Post-purchase programme for first-time buyers (cross-sell from basket rules)** | Returning sessions convert 3.1% vs 0.7% for new; only 7.5% of buyers ordered on two different days | Each +1 pp of repeat rate = 44 more orders, about $2,929 at AOV $66 | Cohort test: half of next month's first-time buyers get the programme; compare 60-day repeat rate |
| 5 | **Plan the next peak around conversion, not only traffic** | Peak revenue/day was +103% vs pre-peak; 53% of the lift came from conversion rate, 44% from traffic | Peak week starts 2020-12-07 ($59,100); revenue falls fast after the shipping cut-off | Track conversion rate weekly against this season's curve from November |

Nobody has run these tests yet. Where the effect of an action is unknown, the value is given per percentage point, with the sample size needed to measure it.

## Who buys next

Each user is scored on what they did in the last 28 days. The model was picked on the week of 2020-12-20 and then judged once on January weeks it never saw (438,845 training and 260,261 test rows; one user can appear on several dates).

| Method | ROC-AUC | PR-AUC | Buyers in the top 10% | Buyers in the top 20% |
|---|---:|---:|---:|---:|
| Hand-written rule | 0.838 | 0.016 | 75% | 77% |
| Logistic regression | 0.908 | 0.023 | 75% | 86% |
| **Gradient boosting** | **0.913** | **0.024** | 74% | **89%** |

At the top 20% the model finds 12 points more buyers than the rule (95% interval 8 to 17). At the top 10% there is no clear difference (-6 to +4 points). So if the team can only contact 10% of users, use the rule: it is simpler and just as good. The test weeks hold only 267 buyers. The scores rank users well but run too high in January, so do not read them as probabilities. The [model card](docs/03_model_card.md) has the limits.

![Purchase propensity page](figures/powerbi_08_purchase_propensity.png)

<details>
<summary>More results: attribution, customers, products and forecast</summary>

**Attribution.** With self-referral re-labelled, last click gives Organic Search 42% of first orders and the Markov model 41%; Direct moves from 18% to 19%. 53% of buyers used more than one session.

![Attribution page](figures/powerbi_04_attribution.png)

**Customers.** Shoppers are 2.7% of engaged visitors and bring 70% of revenue. Only 7.5% of buyers ordered on two different days, and 4.3% of new visitors return the next week. 'At risk' buyers (580) hold 23% of revenue. A clustering of engaged visitors shows the same pattern: 2.7% of them bring 70% of revenue.

![Customers page](figures/powerbi_07_customers.png)

**Products.** Apparel is 47% of revenue; 286 of 963 products make 80%. 58% of orders have 2+ items, but 72% of frequent pairs are colour or city variants of one product; 11 genuine cross-sell pairs remain. The strongest genuine pair is *YouTube Icon Tee Charcoal* with *YouTube Twill Sandwich Cap Black* (lift 10.7).

![Products and basket page](figures/powerbi_06_products_and_basket.png)

**Forecast.** Next 14 days: about 567 orders (80% band 295-1,053), about $34,276 at the recent $60 AOV. Holt-Winters beat the seasonal naive only slightly (WAPE 42% vs 44%) on post-holiday weeks: plan with the band, not the line.

![Forecast page](figures/powerbi_09_forecast.png)

</details>

## How it is built

| Stage | What happens | Where |
|---|---|---|
| Questions | Who decides what, and one definition per metric | [business requirements](docs/01_business_requirements.md) |
| Model | BigQuery SQL turns 4.3 million raw events into five tables. A dry run stops any query that would cost too much; the whole build bills 10.6 GB. | [sql](sql/), [data model](docs/02_data_model.md) |
| Data tests | 15 tests: 12 pass, 3 are documented warnings, 0 fail | [sql/tests](sql/tests/) |
| Analysis | Confidence intervals, the purchase model, attribution, segments, forecast | [src/ga4shop](src/ga4shop/) |
| Report | 10 Power BI pages, one question each. 14 of 14 figures match the Python results. | [PDF](reports/GA4Shop_PowerBI_report.pdf), [PBIP](powerbi/), [page plan](docs/report_spec.md) |
| Scoring service | A small FastAPI app scores up to 10,000 users per call and checks its inputs | [api/main.py](api/main.py) |

GitHub Actions reruns the analysis on every change from a saved copy of the five tables, and compares the numbers with [`results/metrics.json`](results/metrics.json). This page is generated from that file.

## Limits

- Revenue is not recorded from 2021-01-26 (82% of later orders show $0): revenue metrics stop on 2021-01-25.
- Self-referral: the store's own domains appear as referral (32% of revenue).
- 26% of sessions carry no source/medium.
- 52% of purchase sessions have no tracked checkout event: funnel rates are lower bounds.
- Google obfuscates this sample (values replaced by <Other> / (data deleted), revenue altered): results describe the sample, not Google's business.
- No marketing cost in the export: attribution gives revenue credit, not ROAS.
- Three months and one holiday season: no lifetime value, short forecast horizon.

## Run it yourself

The five tables are saved in [`data/marts`](data/marts/) (34 MB), so no Google Cloud account is needed for the analysis.

```powershell
pip install -r requirements.txt
pip install -e .
python -m ga4shop                      # analysis -> results/, models/
python -m ga4shop.powerbi_export       # tables for Power BI
python -m ga4shop.report               # this README
pytest -q
uvicorn api.main:app --reload          # scoring service, http://127.0.0.1:8000/docs
```

To rebuild from the raw events, sign in with `gcloud auth login`, set `project_id` in `config/config.yaml`, and run `python -m ga4shop.pipeline`.

To refresh the Power BI file, open `powerbi/GA4Shop.pbip` and set the parameter `CsvFolder` to the full path of `powerbi/data` on your computer.

## Use of AI

I used AI to write code, tests and text in this project. The questions, the metric definitions and the conclusions are my responsibility. [What the AI got wrong, and how it was caught](docs/ai_corrections.md).

## Licence

Code: [MIT](LICENSE). Data: Google's public BigQuery sample `ga4_obfuscated_sample_ecommerce`; for its terms, see the source.
