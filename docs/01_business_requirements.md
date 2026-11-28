# Business requirements (BA)

Written before any analysis, so that every chart and model in this repo answers a question someone
asked. Numbers are deliberately absent here: they live in `results/metrics.json` and the README.

## 1. Context

The **Google Merchandise Store** sells branded apparel, drinkware, bags and office goods online. Its
GA4 property exports raw events to BigQuery. The data covers **2020-11-01 to 2021-01-31**: the
whole holiday season (Black Friday, Cyber Monday, Christmas) and the January slowdown after it.

## 2. Stakeholders and what they decide

| Stakeholder | Decision they own | What they need from this project |
|---|---|---|
| Head of e-commerce | Where to spend the next quarter's effort: traffic, conversion or retention | One-page health check and a ranked list of opportunities with their size |
| Performance marketing lead | Channel budget split | How much revenue each channel really drives, not only last click |
| UX / product owner | Which part of the funnel to fix first | Where buyers drop, on which device, and how big the gap is |
| CRM lead | Who to target with remarketing and what to offer | A scored list of users likely to buy soon, segments, cross-sell pairs |
| Finance | Stock and cash planning for the next weeks | A short-term revenue forecast with an honest error band |

## 3. Questions by analysis level

| Level | Question | Method | Owner role |
|---|---|---|---|
| 1. Descriptive - *what happened?* | How did traffic, conversion and revenue move week by week? Which categories and products carry revenue? | KPI tree, daily/weekly trends, Pareto | DA |
| 2. Diagnostic - *why?* | Where in the funnel are buyers lost, and does it differ by device and channel? Did the holiday peak bring better or just more traffic? Do new customers come back? | Ordered funnel, significance tests with confidence intervals, cohort retention, period comparison | DA |
| 3. Predictive - *what will happen?* | Which users will buy in the next 14 days? What will daily revenue be in the next two weeks? | Propensity model with time-based validation; time-series forecast with backtest | DS |
| 4. Attribution and segmentation - *who and what drives it?* | What share of revenue does each channel deserve when users visit several times? What customer groups exist, and which products sell together? | Markov-chain attribution vs rule-based models; RFM and behavioural clustering; market-basket rules | DS / DA |
| 5. Prescriptive - *what should we do, and what is it worth?* | Which three actions should the business take, sized in money, and how would we test them? | Opportunity sizing from observed gaps, targeting curve, experiment design (power and duration) | DA / BA |

## 4. KPI definitions (the contract every layer uses)

| KPI | Definition | Grain |
|---|---|---|
| Users | Distinct `user_pseudo_id` | day / period |
| Sessions | Distinct `user_pseudo_id` + `ga_session_id` | day / period |
| Engaged session | Session with `session_engaged = 1` (GA4 rule: > 10 s, a conversion, or 2+ page views) | session |
| Session channel | First non-empty `source` / `medium` seen in the session, mapped to the default channel grouping | session |
| Orders | Distinct `transaction_id` on `purchase` events (duplicate purchase events removed) | order |
| Revenue | Sum of `purchase_revenue_in_usd` over distinct orders | order |
| Conversion rate | Sessions with a purchase / sessions | session |
| AOV | Revenue / orders | order |
| Funnel step reached | Session has the step's event **after** the previous step's event (ordered funnel) | session |
| Repeat customer | Buyer with 2+ orders in the window | user |

## 5. Scope and constraints

- **In scope:** web store behaviour, channel attribution, funnel, products, customers, short-term forecast.
- **Out of scope:** marketing cost. The export has no spend, so **no ROAS or CAC is computed** -
  attribution gives revenue credit, not return on spend.
- **Data is obfuscated by Google:** some values are replaced by `<Other>` or `(data deleted)`, and
  revenue is altered. Results describe this sample; they are not Google's real business numbers.
- **Three months only:** customer lifetime value and seasonality beyond one holiday season cannot be
  estimated reliably; the forecast horizon is kept short.
- **Privacy:** only Google's pseudonymous ids are used (already public in the sample); the committed mart snapshot
  contains no other identifier.

## 6. Deliverables

| Deliverable | Role | Location |
|---|---|---|
| This requirements document and the decision log | BA | `docs/` |
| BigQuery ELT (staging -> intermediate -> marts) with data-quality tests and a cost guard | DE | `sql/`, `src/ga4shop/pipeline.py` |
| Analysis of levels 1-2 | DA | `src/ga4shop/analysis/` |
| Propensity model, forecast, attribution, segmentation, basket rules, model card | DS | `src/ga4shop/models/`, `docs/03_model_card.md` |
| Scoring API that serves the propensity model | BE | `api/` |
| Power BI report built on the outputs of every role | DA | `powerbi/` |
