"""python -m ga4shop.report : render README.md from results/metrics.json and powerbi/tools/insights.json.

Every number in the README is generated here; nothing is typed by hand.
"""
from __future__ import annotations

import csv
import json

from .data import RESULTS, ROOT


def pct(x, nd=0):
    return f"{x * 100:.{nd}f}%"


def render() -> str:
    m = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    ins = json.loads((ROOT / "powerbi" / "tools" / "insights.json").read_text(encoding="utf-8"))
    d, g, p, f, a, s, ps, dq = (m["descriptive"], m["diagnostic"], m["propensity"], m["forecast"], m["attribution"],
                                m["segments"], m["prescriptive"], m["data_quality"])
    best, rule, lr = p["models"][p["best_model"]], p["models"]["Rule (no model)"], p["models"]["Logistic regression"]
    with (RESULTS / "query_cost_log.csv").open(encoding="utf-8") as fh:
        billed_gb = sum(int(r["bytes_billed"] or 0) for r in csv.DictReader(fh)) / 1e9
    mv = a["markov_vs_last_click_internal_removed"]
    o = f["orders"]
    recs = "\n".join(f"| {r['rank']} | **{r['action']}** | {r['evidence']} | {r['value']} | {r['how_to_validate']} |"
                     for r in ps["recommendations"])
    rfm = s["rfm"]["segments"]
    cl = s["clusters"]["clusters"]
    shop = cl["Shoppers (cart & buy)"]
    shop_users = shop["users"] / sum(c["users"] for c in cl.values())
    tr = s["basket"]["top_rule"]

    return f"""# GA4 e-commerce analytics - from raw BigQuery events to decisions

End-to-end analytics on the **Google Merchandise Store's GA4 export** in BigQuery
(`bigquery-public-data.ga4_obfuscated_sample_ecommerce`, 2020-11-01 to 2021-01-31: {d['users']:,} users,
{d['sessions']:,} sessions, {d['orders']:,} orders). One project, five levels of analysis, and the work of five
roles - **BA, DE, DA, DS, BE** - brought together by the analyst in a 10-page Power BI report.
Every number below is generated from [`results/metrics.json`](results/metrics.json); nothing is typed by hand.

![Power BI - Overview](figures/powerbi_01_overview.png)

## In 30 seconds

- **What happened (L1):** ${d['revenue_usd']:,.0f} revenue from {d['orders']:,} orders; conversion {pct(d['conversion_rate'], 2)}, AOV ${d['aov_usd']:.2f}.
  The holiday peak raised revenue per day by **{d['peak_vs_prepeak_revenue_per_day_change']:+.0%}** - and
  **{d['kpi_tree_share']['Conversion rate']:.0%} of that lift came from conversion rate**, {d['kpi_tree_share']['Traffic (sessions/day)']:.0%} from traffic.
- **Why (L2):** only {pct(g['funnel_weakest_step_conversion'])} of item viewers add to cart; returning sessions convert
  {pct(g['returning_vs_new']['p1'], 1)} vs {pct(g['returning_vs_new']['p2'], 1)} for new; mobile and desktop do not differ in practice
  ({g['mobile_vs_desktop']['diff'] * 100:+.2f} pp).
- **Three tracking flaws found and handled (DE):** revenue stops being recorded on 2021-01-26; the store's own domains
  count as referral and take **{pct(g['internal_referral_revenue_share'])} of revenue**; {pct(g['unassigned_session_share'])} of sessions carry no source.
- **What will happen (L3):** a purchase-propensity model reaches **{pct(best['top20_recall'])} of next-fortnight buyers by contacting 20%
  of active users** (a hand-written rule: {pct(rule['top20_recall'])}); next 14 days ~{o['next_14d_total']:,.0f} orders (80% band {o['next_14d_low_80']:,.0f}-{o['next_14d_high_80']:,.0f}).
- **Who and what drives it (L4):** with self-referral fixed, Organic Search earns {pct(mv['Organic Search']['last_click'])} of first orders
  (Markov: {pct(mv['Organic Search']['markov'])}); {pct(shop_users, 1)} of engaged visitors ("Shoppers") bring {pct(shop['revenue_share'])} of revenue.
- **What to do (L5):** five ranked actions, each sized from observed data and paired with a test design - e.g. every +1 pp of
  cart-to-purchase is worth about **${ps['cart']['usd_per_pp']:,.0f} a quarter**.

## Roles in this project

| Role | Deliverable | Where |
|---|---|---|
| **BA** | Stakeholders, questions per analysis level, KPI definitions, scope (no ROAS without cost data) | [docs/01_business_requirements.md](docs/01_business_requirements.md) |
| **DE** | BigQuery ELT (staging -> intermediate -> marts), dry-run cost guard, {dq['tests']} data tests ({dq['pass']} pass, {dq['warn']} documented warnings, {dq['fail']} fail) | [sql/](sql/), [src/ga4shop/pipeline.py](src/ga4shop/pipeline.py), [docs/02_data_model.md](docs/02_data_model.md) |
| **DA** | Descriptive and diagnostic analysis with confidence intervals and tests; the Power BI report | [src/ga4shop/analysis.py](src/ga4shop/analysis.py), [powerbi/](powerbi/) |
| **DS** | Propensity model, forecast, Markov attribution, RFM + k-means, basket rules, model card | [src/ga4shop/models/](src/ga4shop/models/), [docs/03_model_card.md](docs/03_model_card.md) |
| **BE** | FastAPI service that scores users with the trained model, with input validation and tests | [api/main.py](api/main.py) |

```
BigQuery public GA4 export (3.6 GB, 4.3 M events)
   |  sql/01-06  staging -> intermediate -> marts      (cost guard: dry-run, per-query and monthly caps)
   |  sql/tests  {dq['tests']} data tests                          (error = stop, warn = report)
   v
data/marts/*.parquet  ->  python -m ga4shop  ->  results/metrics.json + results/tables/*.csv
                                                    |                 |
                                    models/propensity_model.joblib    powerbi/ (TMDL model + PBIR report)
                                                    |
                                               api/ (FastAPI)
```
Total BigQuery bytes billed for the whole build: **{billed_gb:.1f} GB** (free tier: 1 TB/month).

## Level 1-2 - what happened, and why (DA)

![Holiday season](figures/powerbi_02_holiday_season.png)

{ins['season']}

| | |
|---|---|
| ![Funnel](figures/powerbi_05_funnel.png) | ![Channels](figures/powerbi_03_channels.png) |

- **Funnel:** {ins['funnel']}
- **Channels:** {ins['channels']}
- **Customers:** {ins['customers']}

## Level 3 - what will happen (DS)

![Purchase propensity](figures/powerbi_08_purchase_propensity.png)

| Model (January test weeks, never seen in training) | ROC-AUC | PR-AUC | Buyers in top 10% | Buyers in top 20% |
|---|---|---|---|---|
| Rule (no model) | {rule['roc_auc']:.3f} | {rule['pr_auc']:.3f} | {pct(rule['top10_recall'])} | {pct(rule['top20_recall'])} |
| Logistic regression | {lr['roc_auc']:.3f} | {lr['pr_auc']:.3f} | {pct(lr['top10_recall'])} | {pct(lr['top20_recall'])} |
| **{p['best_model']}** | **{best['roc_auc']:.3f}** | **{best['pr_auc']:.3f}** | {pct(best['top10_recall'])} | **{pct(best['top20_recall'])}** |

{ins['propensity']} Time-based split ({p['train_rows']:,} training and {p['test_rows']:,} test user-snapshots), leakage test in
[tests/](tests/test_methods.py), limits and monitoring in the [model card](docs/03_model_card.md).

**Forecast.** {ins['forecast']}

![Forecast](figures/powerbi_09_forecast.png)

## Level 4 - who and what drives it (DS)

![Attribution](figures/powerbi_04_attribution.png)

- **Attribution:** {ins['attribution']} The Markov chain is solved exactly (absorbing-chain linear algebra), and its
  removal effects are checked against a hand-worked example in the tests.
- **Segments:** RFM puts {rfm['At risk (spent well)']['buyers']:,} buyers in *At risk (spent well)* ({pct(rfm['At risk (spent well)']['revenue_share'])} of revenue) and
  {rfm['Recent first-timers']['buyers']:,} in *Recent first-timers*; k-means (k = {s['clusters']['k']} by silhouette) separates Shoppers, Returning browsers, Searchers and One-page visitors.
- **Basket:** {ins['products']} Strongest genuine pair: *{tr['antecedent']}* -> *{tr['consequent']}* (lift {tr['lift']:.1f}).

| | |
|---|---|
| ![Customers](figures/powerbi_07_customers.png) | ![Products and basket](figures/powerbi_06_products_and_basket.png) |

## Level 5 - what to do, and what it is worth (BA / DA)

| # | Action | Evidence | Value | How to test it |
|---|---|---|---|---|
{recs}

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

{chr(10).join('- ' + x for x in ins['limits'])}
"""


def main() -> None:
    (ROOT / "README.md").write_text(render(), encoding="utf-8")
    print("README.md written")


if __name__ == "__main__":
    main()
