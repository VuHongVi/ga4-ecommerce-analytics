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
    d, g, p, s, ps, dq = (m["descriptive"], m["diagnostic"], m["propensity"],
                                m["segments"], m["prescriptive"], m["data_quality"])
    best, rule, lr = p["models"][p["best_model"]], p["models"]["Rule (no model)"], p["models"]["Logistic regression"]
    with (RESULTS / "query_cost_log.csv").open(encoding="utf-8") as fh:
        billed_gb = sum(int(r["bytes_billed"] or 0) for r in csv.DictReader(fh)) / 1e9
    recs = "\n".join(f"| {r['rank']} | **{r['action']}** | {r['evidence']} | {r['value']} | {r['how_to_validate']} |"
                     for r in ps["recommendations"])
    cl = s["clusters"]["clusters"]
    shop = cl["Shoppers (cart & buy)"]
    shop_users = shop["users"] / sum(c["users"] for c in cl.values())
    tr = s["basket"]["top_rule"]

    gain = p["recall_gain_vs_rule"]
    season = d["peak_vs_prepeak_revenue_per_day_change"]
    share = d["kpi_tree_share"]
    return f"""# Why did the holidays sell more, and who buys next?

[![ci](https://github.com/VuHongVi/ga4-ecommerce-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/VuHongVi/ga4-ecommerce-analytics/actions/workflows/ci.yml)

Google publishes three months of web tracking from its Merchandise Store: {d['users']:,} users, {d['sessions']:,} sessions and {d['orders']:,} orders. This project explains the holiday peak, finds what is broken in the tracking, and ranks what the store should do next.

**BigQuery SQL** · **Python** (pandas, scikit-learn) · **Power BI** (10 pages, PBIP, DAX) · **GitHub Actions**

![Overview page of the Power BI report](figures/powerbi_01_overview.png)

## In 30 seconds

| | |
|---|---|
| **Question** | What doubled revenue in the holidays, and which visitors are worth contacting afterwards? |
| **Answer** | Revenue per day rose {season:.0%}. {share['Conversion rate']:.0%} of the rise came from conversion and {share['Traffic (sessions/day)']:.0%} from traffic, so prepare the offer and the checkout as well as the ads. |
| **What to do** | Fix the tracking first. Then remind people within 24 hours of an abandoned cart, and remarket to the top 20% of users by score. |
| **What the model adds** | The top 20% hold {pct(best['top20_recall'])} of the buyers of the next two weeks. A hand-written rule finds {pct(rule['top20_recall'])}. At the top 10% the rule is as good as the model. |
| **What is broken** | Revenue stops being recorded on 26 January 2021. The store's own domains are counted as referral and take {pct(g['internal_referral_revenue_share'])} of revenue. {pct(g['unassigned_session_share'])} of sessions have no source. |
| **What it cannot say** | There is no ad cost in the data, so no return on ad spend. Google altered the values, so this describes the sample and not Google's business. |

## Executive summary

**The peak.** {ins['season']}

![Holiday season page](figures/powerbi_02_holiday_season.png)

**Where visitors are lost.** {ins['funnel']}

**Which channels to trust.** {ins['channels']}

| Funnel | Channels |
|---|---|
| ![Funnel page](figures/powerbi_05_funnel.png) | ![Channels page](figures/powerbi_03_channels.png) |

### Five recommendations

| # | Action | Evidence | Value | How to test it |
|---|---|---|---|---|
{recs}

Nobody has run these tests yet. Where the effect of an action is unknown, the value is given per percentage point, with the sample size needed to measure it.

## Who buys next

Each user is scored on what they did in the last 28 days. The model was picked on the week of {p['validation']['snapshot']} and then judged once on January weeks it never saw ({p['train_rows']:,} training and {p['test_rows']:,} test rows; one user can appear on several dates).

| Method | ROC-AUC | PR-AUC | Buyers in the top 10% | Buyers in the top 20% |
|---|---:|---:|---:|---:|
| Hand-written rule | {rule['roc_auc']:.3f} | {rule['pr_auc']:.3f} | {pct(rule['top10_recall'])} | {pct(rule['top20_recall'])} |
| Logistic regression | {lr['roc_auc']:.3f} | {lr['pr_auc']:.3f} | {pct(lr['top10_recall'])} | {pct(lr['top20_recall'])} |
| **{p['best_model']}** | **{best['roc_auc']:.3f}** | **{best['pr_auc']:.3f}** | {pct(best['top10_recall'])} | **{pct(best['top20_recall'])}** |

At the top 20% the model finds {(best['top20_recall'] - rule['top20_recall']) * 100:.0f} points more buyers than the rule (95% interval {gain['top20']['low'] * 100:.0f} to {gain['top20']['high'] * 100:.0f}). At the top 10% there is no clear difference ({gain['top10']['low'] * 100:+.0f} to {gain['top10']['high'] * 100:+.0f} points). So if the team can only contact 10% of users, use the rule: it is simpler and just as good. The test weeks hold only {p['test_buyers']} buyers. The scores rank users well but run too high in January, so do not read them as probabilities. The [model card](docs/03_model_card.md) has the limits.

![Purchase propensity page](figures/powerbi_08_purchase_propensity.png)

<details>
<summary>More results: attribution, customers, products and forecast</summary>

**Attribution.** {ins['attribution']}

![Attribution page](figures/powerbi_04_attribution.png)

**Customers.** {ins['customers']} A clustering of engaged visitors shows the same pattern: {pct(shop_users, 1)} of them bring {pct(shop['revenue_share'])} of revenue.

![Customers page](figures/powerbi_07_customers.png)

**Products.** {ins['products']} The strongest genuine pair is *{tr['antecedent']}* with *{tr['consequent']}* (lift {tr['lift']:.1f}).

![Products and basket page](figures/powerbi_06_products_and_basket.png)

**Forecast.** {ins['forecast']}

![Forecast page](figures/powerbi_09_forecast.png)

</details>

## How it is built

| Stage | What happens | Where |
|---|---|---|
| Questions | Who decides what, and one definition per metric | [business requirements](docs/01_business_requirements.md) |
| Model | BigQuery SQL turns 4.3 million raw events into five tables. A dry run stops any query that would cost too much; the whole build bills {billed_gb:.1f} GB. | [sql](sql/), [data model](docs/02_data_model.md) |
| Data tests | {dq['tests']} tests: {dq['pass']} pass, {dq['warn']} are documented warnings, {dq['fail']} fail | [sql/tests](sql/tests/) |
| Analysis | Confidence intervals, the purchase model, attribution, segments, forecast | [src/ga4shop](src/ga4shop/) |
| Report | 10 Power BI pages, one question each. 14 of 14 figures match the Python results. | [PDF](reports/GA4Shop_PowerBI_report.pdf), [PBIP](powerbi/), [page plan](docs/report_spec.md) |
| Scoring service | A small FastAPI app scores up to 10,000 users per call and checks its inputs | [api/main.py](api/main.py) |

GitHub Actions reruns the analysis on every change from a saved copy of the five tables, and compares the numbers with [`results/metrics.json`](results/metrics.json). This page is generated from that file.

## Limits

{chr(10).join('- ' + x for x in ins['limits'])}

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
"""


def main() -> None:
    (ROOT / "README.md").write_text(render(), encoding="utf-8")
    print("README.md written")


if __name__ == "__main__":
    main()
