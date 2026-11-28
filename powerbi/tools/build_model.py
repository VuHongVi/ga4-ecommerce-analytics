"""Write the GA4Shop semantic model as TMDL from the CSVs in powerbi/data.

    python powerbi/tools/build_model.py

Column types come from the CSVs; measures are listed below. Lineage tags are deterministic.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tmdl import write_model  # noqa: E402

MODEL = "GA4Shop"
PCT = "0.0%"
FORMATS = {
    "conversion_rate": "0.00%", "cr_low": "0.00%", "cr_high": "0.00%", "engaged_rate": PCT, "new_user_share": PCT,
    "revenue_share": PCT, "session_share": PCT, "share_of_change": PCT, "rate_of_sessions": "0.00%",
    "rate_low": "0.00%", "rate_high": "0.00%", "step_conversion": PCT, "retention": PCT, "conversion_share": PCT,
    "cum_share_of_buyers": "0%", "actual_rate": "0.00%", "mean_score": "0.00%", "roc_auc": "0.000", "pr_auc": "0.000",
    "top10_recall": "0%", "top20_recall": "0%", "top10_lift": "0.0", "lift": "0.0", "confidence": PCT, "support": "0.00%",
    "buyer_rate": PCT, "user_share": PCT, "buyer_share": PCT, "wape": PCT, "bias": "+0.0%;-0.0%", "cum_share": "0%",
    "importance": "0.000", "revenue_usd": "$#,0", "aov_usd": "$#,0.00", "revenue_per_session": "$0.00",
    "revenue_per_day": "$#,0", "sessions_per_day": "#,0", "avg_revenue": "$#,0", "value_usd": "$#,0",
    "sessions": "#,0", "users": "#,0", "orders": "#,0", "carted_28": PCT, "past_buyers": PCT,
}
SORT_BY = {"step": "step_order", "period": "period_order"}
HIDDEN = {"severity_order", "period_order"}

KPI = "CALCULATE ( MAX ( kpi_metrics[value] ), kpi_metrics[metric] = \"{}\" )"  # not `kpi`: reserved in DAX
MEASURES = [
    ("Revenue", KPI.format("revenue_usd"), "$#,0", "KPIs", "Distinct orders, Nov 1 - Jan 25 (revenue not recorded after)."),
    ("Orders", KPI.format("orders"), "#,0", "KPIs", "Distinct transactions, Nov 1 - Jan 31."),
    ("Buyers", KPI.format("buyers"), "#,0", "KPIs", ""),
    ("Sessions", KPI.format("sessions"), "#,0", "KPIs", ""),
    ("Conversion Rate", KPI.format("conversion_rate"), "0.00%", "KPIs", "Sessions with a purchase / sessions."),
    ("AOV", KPI.format("aov_usd"), "$#,0.00", "KPIs", "Revenue / orders in the revenue window."),
    ("Purchases Without Checkout", KPI.format("purchase_sessions_without_checkout_share"), "0%", "KPIs", "Tracking gap."),
    ("Cart Users Bought 7d", KPI.format("cart_users_bought_within_7d"), "0%", "KPIs", "Users who added to cart and ordered within 7 days."),
    ("Revenue Weekly", "SUM ( weekly_kpis[revenue_usd] )", "$#,0", "Trend", ""),
    ("Weekly Conversion", "DIVIDE ( SUM ( weekly_kpis[s_purchase] ), SUM ( weekly_kpis[sessions] ) )", "0.00%", "Trend", ""),
    ("Orders Daily", "SUM ( daily_kpis[orders] )", "#,0", "Trend", ""),
    ("Conversion Share", "SUM ( attribution[conversion_share] )", "0.0%", "Attribution", ""),
    ("Cumulative Share of Buyers", "SUM ( propensity_deciles_test[cum_share_of_buyers] )", "0%", "Propensity", ""),
    ("Retention", "SUM ( cohort_retention[retention] )", "0.0%", "Customers", ""),
    ("Actual", "SUM ( forecast_all[actual] )", "#,0", "Forecast", ""),
    ("Forecast", "SUM ( forecast_all[forecast] )", "#,0", "Forecast", "Holt-Winters point forecast."),
    ("Forecast Low", "SUM ( forecast_all[forecast_low] )", "#,0", "Forecast", "80% band, lower (backtest errors)."),
    ("Forecast High", "SUM ( forecast_all[forecast_high] )", "#,0", "Forecast", "80% band, upper (backtest errors)."),
]

if __name__ == "__main__":
    write_model(Path(__file__).resolve().parents[1], MODEL, FORMATS, SORT_BY, HIDDEN, MEASURES)
