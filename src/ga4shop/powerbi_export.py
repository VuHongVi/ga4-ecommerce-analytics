"""python -m ga4shop.powerbi_export : shape results/ into the Power BI model's tables.

Writes powerbi/data/*.csv (the model imports these), powerbi/tools/insights.json (every sentence the
report shows, generated from results/metrics.json - none typed by hand) and
powerbi/tools/reconciliation_query.dax (model vs metrics.json).
"""
from __future__ import annotations

import json
import shutil

import pandas as pd

from .data import RESULTS, ROOT

TABLES = RESULTS / "tables"
OUT = ROOT / "powerbi" / "data"
TOOLS = ROOT / "powerbi" / "tools"
COPY = ["weekly_kpis", "daily_kpis", "kpi_tree", "categories", "products",
        "cohort_retention", "attribution", "propensity_model_comparison", "propensity_importance",
        "propensity_latest_deciles", "forecast_scores", "rfm_segments", "behaviour_clusters", "recommendations"]


def pct(x, nd=0):
    return f"{x * 100:.{nd}f}%"


def kpi_table(m: dict) -> pd.DataFrame:
    d, g, p = m["descriptive"], m["diagnostic"], m["prescriptive"]
    rows = [("revenue_usd", d["revenue_usd"]), ("orders", d["orders"]), ("buyers", d["buyers"]),
            ("sessions", d["sessions"]), ("users", d["users"]), ("conversion_rate", d["conversion_rate"]),
            ("aov_usd", d["aov_usd"]),
            ("purchase_sessions_without_checkout_share", g["purchase_sessions_without_checkout_share"]),
            ("cart_users_bought_within_7d", g["cart_users_bought_within_7d"]), ("cart_users", g["cart_users"]),
            ("repeat_buyer_rate_distinct_days", g["repeat_buyer_rate_distinct_days"]),
            ("cart_usd_per_pp", p["cart"]["usd_per_pp"])]
    return pd.DataFrame(rows, columns=["metric", "value"])


def insights(m: dict) -> dict:
    d, g, pr, fc, at, sg, ps = (m["descriptive"], m["diagnostic"], m["propensity"], m["forecast"],
                                m["attribution"], m["segments"], m["prescriptive"])
    best, rule = pr["models"][pr["best_model"]], pr["models"]["Rule (no model)"]
    kt = d["kpi_tree_share"]
    mv = at["markov_vs_last_click_internal_removed"]
    clusters = sg["clusters"]["clusters"]
    shop = clusters["Shoppers (cart & buy)"]
    shop_users = shop["users"] / sum(c["users"] for c in clusters.values())
    rv, pk, mob = g["returning_vs_new"], g["peak_vs_prepeak_conversion"], g["mobile_vs_desktop"]
    rfm = sg["rfm"]["segments"]
    bk = sg["basket"]
    o = fc["orders"]
    return {
        "overview": f"Peak week (from {d['peak_week_start']}) brought ${d['peak_week_revenue']:,.0f}. Revenue per day rose "
                    f"{d['peak_vs_prepeak_revenue_per_day_change']:+.0%} in the peak vs pre-peak: {kt['Conversion rate']:.0%} of that lift "
                    f"came from conversion rate, {kt['Traffic (sessions/day)']:.0%} from traffic and {kt['Average order value']:.0%} from order value.",
        "season": f"Peak conversion was {pct(pk['p1'], 2)} vs {pct(pk['p2'], 2)} pre-peak ({pk['rel']:+.0%}, 95% CI "
                  f"{pk['ci_low'] * 100:+.2f} to {pk['ci_high'] * 100:+.2f} pp): the holiday brought better-intent visitors, not just more. "
                  f"After the Dec 20 shipping cut-off conversion fell to {pct(d['period_conversion']['Post-peak (Dec 21-Jan 25)'], 2)} "
                  f"and AOV to ${d['period_aov']['Post-peak (Dec 21-Jan 25)']:.0f}.",
        "channels": f"The store's own domains, counted as referral, take {g['internal_referral_revenue_share']:.0%} of revenue on "
                    f"{g['internal_referral_session_share']:.0%} of sessions. {g['unassigned_session_share']:.0%} of sessions carry no source at all and "
                    f"produced {g['unassigned_purchase_sessions']} purchase session. Channel decisions need both fixed first.",
        "attribution": f"With self-referral re-labelled, last click gives Organic Search {mv['Organic Search']['last_click']:.0%} of first orders and "
                       f"the Markov model {mv['Organic Search']['markov']:.0%}; Direct moves from {mv['Direct']['last_click']:.0%} to "
                       f"{mv['Direct']['markov']:.0%}. {at['internal removed']['multi_touch_share_of_conversions']:.0%} of buyers used more than one session.",
        "funnel": f"Only {pct(g['funnel_weakest_step_conversion'])} of item viewers add to cart - the weakest step. Returning sessions convert "
                  f"{pct(rv['p1'], 1)} vs {pct(rv['p2'], 1)} for new ({rv['rel'] + 1:.1f}x). Mobile and desktop differ by "
                  f"{mob['diff'] * 100:+.2f} pp: no device problem. {g['purchase_sessions_without_checkout_share']:.0%} of purchase sessions "
                  f"have no tracked checkout - funnel rates are lower bounds.",
        "products": f"{d['top_category']} is {d['top_category_share']:.0%} of revenue; {d['products_for_80pct_revenue']} of {d['products_sold']} products "
                    f"make 80%. {bk['multi_item_order_share']:.0%} of orders have 2+ items, but {bk['variant_rule_share']:.0%} of frequent pairs are colour or "
                    f"city variants of one product; {bk['cross_sell_rules'] // 2} genuine cross-sell pairs remain.",
        "customers": f"Shoppers are {shop_users:.1%} of engaged visitors and bring {shop['revenue_share']:.0%} of revenue. Only "
                     f"{g['repeat_buyer_rate_distinct_days']:.1%} of buyers ordered on two different days, and {pct(g['week1_retention_mean'], 1)} of new "
                     f"visitors return the next week. 'At risk' buyers ({rfm['At risk (spent well)']['buyers']}) hold "
                     f"{rfm['At risk (spent well)']['revenue_share']:.0%} of revenue.",
        "propensity": f"On January weeks the model never saw, the top 10% of scores held {best['top10_recall']:.0%} of next-14-day buyers "
                      f"({best['top10_lift']:.1f}x random) - the same as a hand-written rule ({rule['top10_recall']:.0%}). The model earns its keep "
                      f"lower down: top 20% = {best['top20_recall']:.0%} of buyers vs {rule['top20_recall']:.0%}. Use scores to rank; they run high in January.",
        "forecast": f"Next 14 days: about {o['next_14d_total']:,.0f} orders (80% band {o['next_14d_low_80']:,.0f}-{o['next_14d_high_80']:,.0f}), "
                    f"about ${fc['next_14d_revenue_usd']:,.0f} at the recent ${fc['recent_aov_usd']:.0f} AOV. Holt-Winters beat the seasonal naive "
                    f"only slightly (WAPE {o['wape']:.0%} vs {o['naive_wape']:.0%}) on post-holiday weeks: plan with the band, not the line.",
        "recommendations": [{"rank": r["rank"], "action": r["action"], "value": r["value"], "test": r["how_to_validate"]}
                            for r in ps["recommendations"]],
        "limits": [
            f"Revenue is not recorded from 2021-01-26 ({g['zero_revenue_orders_after_window']:.0%} of later orders show $0): revenue metrics stop on 2021-01-25.",
            f"Self-referral: the store's own domains appear as referral ({g['internal_referral_revenue_share']:.0%} of revenue).",
            f"{g['unassigned_session_share']:.0%} of sessions carry no source/medium.",
            f"{g['purchase_sessions_without_checkout_share']:.0%} of purchase sessions have no tracked checkout event: funnel rates are lower bounds.",
            "Google obfuscates this sample (values replaced by <Other> / (data deleted), revenue altered): results describe the sample, not Google's business.",
            "No marketing cost in the export: attribution gives revenue credit, not ROAS.",
            "Three months and one holiday season: no lifetime value, short forecast horizon.",
        ],
    }


def reconciliation(m: dict) -> str:
    d, g = m["descriptive"], m["diagnostic"]
    q = chr(34)
    checks = [
        ("[Revenue]", d["revenue_usd"], 0.5), ("[Orders]", d["orders"], 0), ("[Sessions]", d["sessions"], 0),
        ("[Conversion Rate]", d["conversion_rate"], 1e-6), ("[AOV]", d["aov_usd"], 1e-3),
        ("SUM ( weekly_kpis[orders] )", d["orders"], 0), ("SUM ( daily_kpis[sessions] )", d["sessions"], 0),
        # weekly chart leaves the partial last week blank; adding back its recorded day (Jan 25) gives total revenue.
        # Daily/weekly revenue is dated by session start, the KPI by order time: orders in sessions that cross
        # midnight on Jan 25 -> 26 sit on different sides of the cut-off, so allow $50.
        ("SUM ( weekly_kpis[revenue_usd] ) + CALCULATE ( SUM ( daily_kpis[revenue_usd] ), daily_kpis[date] >= DATE ( 2021, 1, 25 ) )",
         d["revenue_usd"], 50),
        (f"CALCULATE ( SUM ( channels[revenue_share] ), channels[channel] = {q}Internal referral{q} )", g["internal_referral_revenue_share"], 1e-6),
        (f"CALCULATE ( SUM ( funnel[step_conversion] ), funnel[dimension] = {q}All{q}, funnel[step] = {q}Add to cart{q} )", g["funnel_weakest_step_conversion"], 1e-6),
        (f"CALCULATE ( [Conversion Share], attribution[view] = {q}internal removed{q}, attribution[model] = {q}Last click{q}, attribution[channel] = {q}Organic Search{q} )",
         m["attribution"]["markov_vs_last_click_internal_removed"]["Organic Search"]["last_click"], 1e-6),
        (f"CALCULATE ( MAX ( propensity_deciles_test[cum_share_of_buyers] ), propensity_deciles_test[decile] = 2, propensity_deciles_test[model] = {q}{m['propensity']['best_model']}{q} )",
         m["propensity"]["models"][m["propensity"]["best_model"]]["top20_recall"], 1e-6),
        (f"CALCULATE ( [Forecast], forecast_all[metric] = {q}orders{q} )", m["forecast"]["orders"]["next_14d_total"], 1e-3),
        ("COUNTROWS ( data_quality )", m["data_quality"]["tests"], 0),
    ]
    rows = ",\n".join(f'ROW ( "check_id", {i}, "measure", "{e.replace(q, chr(39))}", "expected", {float(v)!r}, "actual", {e}, "tol", {t:.12f} )'
                      for i, (e, v, t) in enumerate(checks, 1))
    return ("// Generated by python -m ga4shop.powerbi_export from results/metrics.json.\n"
            "// Run against the open GA4Shop model; every row must say PASS.\n"
            f"EVALUATE\nVAR t = UNION (\n{rows}\n)\n"
            'RETURN ADDCOLUMNS ( t, "result", IF ( ABS ( [actual] - [expected] ) <= [tol], "PASS", "FAIL" ) )\nORDER BY [check_id]\n')


def main() -> None:
    m = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    for name in COPY:
        shutil.copy(TABLES / f"{name}.csv", OUT / f"{name}.csv")
    ch = pd.read_csv(TABLES / "channels.csv")
    ch["is_tracking_artefact"] = ch.channel.isin(["Internal referral", "Unassigned"]).astype(int)
    ch.to_csv(OUT / "channels.csv", index=False)
    pd.concat([pd.read_csv(TABLES / f"{n}.csv") for n in ["funnel", "funnel_device", "funnel_user_type"]]) \
        .to_csv(OUT / "funnel.csv", index=False)
    # gains curve: add the (0, 0) start and a random-targeting line
    dec = pd.read_csv(TABLES / "propensity_deciles_test.csv")[["decile", "model", "cum_share_of_buyers", "lift", "actual_rate", "mean_score"]]
    start = pd.DataFrame({"decile": 0, "model": dec.model.unique(), "cum_share_of_buyers": 0.0})
    rnd = pd.DataFrame({"decile": range(0, 11), "model": "Random", "cum_share_of_buyers": [i / 10 for i in range(11)]})
    pd.concat([start, dec, rnd]).sort_values(["model", "decile"]).to_csv(OUT / "propensity_deciles_test.csv", index=False)
    # forecast: history + forecast in one long table (one date axis)
    h = pd.read_csv(TABLES / "forecast_history.csv")
    f = pd.read_csv(TABLES / "forecast.csv")
    pd.concat([h.assign(kind="actual"), f.rename(columns={"low_80": "forecast_low", "high_80": "forecast_high"}).assign(kind="forecast")]) \
        [["date", "metric", "kind", "actual", "forecast", "forecast_low", "forecast_high"]].to_csv(OUT / "forecast_all.csv", index=False)
    b = pd.read_csv(TABLES / "basket_rules.csv")
    b[~b.variant_pair].sort_values(["lift", "orders_together"], ascending=False) \
        .drop_duplicates(subset=["orders_together", "lift"]).head(15).to_csv(OUT / "basket_rules.csv", index=False)
    dq = pd.read_csv(RESULTS / "data_quality.csv")
    dq["severity_order"] = dq.status.map({"FAIL": 0, "WARN": 1, "PASS": 2})
    # 'detail' mixes counts and dollar amounts: show it as plain text, no forced decimals
    dq["detail"] = dq.detail.map(lambda v: "" if pd.isna(v) else f"{float(v):,.0f}" if float(v) >= 100 else f"{float(v):g}")
    per = pd.read_csv(TABLES / "periods.csv")
    per["period_order"] = range(1, len(per) + 1)
    per.to_csv(OUT / "periods.csv", index=False)
    dq.sort_values(["severity_order", "test"]).to_csv(OUT / "data_quality.csv", index=False)
    kpi_table(m).to_csv(OUT / "kpi_metrics.csv", index=False)
    TOOLS.mkdir(parents=True, exist_ok=True)
    (TOOLS / "insights.json").write_text(json.dumps(insights(m), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (TOOLS / "reconciliation_query.dax").write_text(reconciliation(m), encoding="utf-8")
    print(f"{len(list(OUT.glob('*.csv')))} tables -> powerbi/data; insights.json; reconciliation_query.dax")


if __name__ == "__main__":
    main()
