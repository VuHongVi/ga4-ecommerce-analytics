"""Levels 1-2 (DA): descriptive - what happened - and diagnostic - why.

Every function returns (metrics: dict, tables: dict[str, DataFrame]). Tables are written to
results/tables/*.csv and feed the Power BI model; metrics go to results/metrics.json.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import data as D

# Session funnel. add_shipping_info / add_payment_info are too sparsely tracked in this sample to be
# funnel steps (see diagnostic: tracking gaps), so the funnel ends with purchase after checkout.
STEPS = [("f_view_item", "View item"), ("f_add_to_cart", "Add to cart"), ("f_begin_checkout", "Begin checkout"),
         ("f_checkout_purchase", "Purchase")]


def wilson(k, n, z=1.96):
    k, n = np.asarray(k, float), np.asarray(n, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = k / n
        d = 1 + z**2 / n
        c = (p + z**2 / (2 * n)) / d
        h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return c - h, c + h


def two_prop(k1, n1, k2, n2):
    """Difference p1 - p2 with a 95% Wald CI and a chi-square p-value."""
    p1, p2 = k1 / n1, k2 / n2
    se = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    chi = stats.chi2_contingency([[k1, n1 - k1], [k2, n2 - k2]], correction=False)
    return {"p1": p1, "p2": p2, "diff": p1 - p2, "ci_low": p1 - p2 - 1.96 * se, "ci_high": p1 - p2 + 1.96 * se,
            "rel": (p1 - p2) / p2 if p2 else np.nan, "p_value": float(chi.pvalue)}


# ============================================================== level 1: descriptive
def descriptive() -> tuple[dict, dict]:
    s, o, i, d = D.sessions(), D.orders(), D.order_items(), D.daily()
    oc = o[o.revenue_complete]
    m = {
        "users": int(s.user_pseudo_id.nunique()),
        "sessions": int(len(s)),
        "engaged_session_rate": float(s.is_engaged.mean()),
        "orders": int(len(o)),
        "buyers": int(o.user_pseudo_id.nunique()),
        "revenue_usd": float(oc.revenue_usd.sum()),
        "orders_revenue_window": int(len(oc)),
        "conversion_rate": float(s.f_purchase.mean()),
        "aov_usd": float(oc.revenue_usd.mean()),
        "revenue_per_session": float(oc.revenue_usd.sum() / (s.session_date <= D.REVENUE_END).sum()),
        "revenue_window_end": str(D.REVENUE_END.date()),
    }
    # weekly KPI trend
    d = d.copy()
    d["week_start"] = d["date"] - pd.to_timedelta(d["date"].dt.weekday, unit="D")
    w = d.groupby("week_start").agg(days=("date", "size"), users=("users", "sum"), sessions=("sessions", "sum"),
                                    orders=("orders", "sum"), revenue_usd=("revenue_usd", lambda x: x.sum(min_count=len(x))),
                                    s_purchase=("s_purchase", "sum")).reset_index()
    w["conversion_rate"] = w.s_purchase / w.sessions
    w["aov_usd"] = w.revenue_usd / w.orders
    peak = w.loc[w.revenue_usd.idxmax()]
    m["peak_week_start"], m["peak_week_revenue"] = str(peak.week_start.date()), float(peak.revenue_usd)

    # KPI tree: revenue = sessions x conversion x AOV, peak vs pre-peak (per day, log decomposition)
    per = []
    for name, (a, b) in D.PERIODS.items():
        ss = s[(s.session_date >= a) & (s.session_date <= b)]
        oo = oc[(oc.order_date >= a) & (oc.order_date <= b)]
        days = (b - a).days + 1
        per.append({"period": name, "days": days, "sessions_per_day": len(ss) / days,
                    "conversion_rate": ss.f_purchase.mean(), "aov_usd": oo.revenue_usd.mean(),
                    "revenue_per_day": oo.revenue_usd.sum() / days, "new_user_share": ss.is_new_user.mean(),
                    "orders": len(oo), "sessions": len(ss), "purchase_sessions": int(ss.f_purchase.sum())})
    per = pd.DataFrame(per)
    m["period_conversion"] = {r.period: float(r.conversion_rate) for r in per.itertuples()}
    m["period_aov"] = {r.period: float(r.aov_usd) for r in per.itertuples()}
    a, b = per.iloc[0], per.iloc[1]
    logs = {"Traffic (sessions/day)": np.log(b.sessions_per_day / a.sessions_per_day),
            "Conversion rate": np.log(b.conversion_rate / a.conversion_rate),
            "Average order value": np.log(b.aov_usd / a.aov_usd)}
    total = sum(logs.values())
    tree = pd.DataFrame([{"driver": k, "log_change": v, "share_of_change": v / total} for k, v in logs.items()])
    m["peak_vs_prepeak_revenue_per_day_change"] = float(b.revenue_per_day / a.revenue_per_day - 1)
    m["kpi_tree_share"] = {r.driver: float(r.share_of_change) for r in tree.itertuples()}

    # categories and products (revenue-complete window)
    ic = i[i.order_date <= D.REVENUE_END]
    cat = ic.groupby("item_category").agg(revenue_usd=("item_revenue_usd", "sum"), units=("quantity", "sum"),
                                          orders=("order_id", "nunique")).sort_values("revenue_usd", ascending=False).reset_index()
    cat["revenue_share"] = cat.revenue_usd / cat.revenue_usd.sum()
    prod = ic.groupby(["item_id", "item_name", "item_category"]).agg(revenue_usd=("item_revenue_usd", "sum"),
                                                                    units=("quantity", "sum"), orders=("order_id", "nunique")).reset_index()
    prod = prod.sort_values("revenue_usd", ascending=False).reset_index(drop=True)
    prod["rank"] = np.arange(1, len(prod) + 1)
    prod["cum_share"] = prod.revenue_usd.cumsum() / prod.revenue_usd.sum()
    m["products_sold"] = int(len(prod))
    m["top20pct_products_revenue_share"] = float(prod.revenue_usd.head(int(np.ceil(len(prod) * 0.2))).sum() / prod.revenue_usd.sum())
    m["products_for_80pct_revenue"] = int((prod.cum_share < 0.8).sum() + 1)
    m["top_category"], m["top_category_share"] = cat.item_category[0], float(cat.revenue_share[0])
    return m, {"weekly_kpis": w, "daily_kpis": d, "periods": per, "kpi_tree": tree, "categories": cat, "products": prod}


# ============================================================== level 2: diagnostic
def _funnel(df: pd.DataFrame, by: str | None) -> pd.DataFrame:
    groups = [("All", df)] if by is None else list(df.groupby(by, observed=True))
    rows = []
    for g, x in groups:
        n = len(x)
        prev = n
        for order, (col, label) in enumerate(STEPS, 1):
            k = int(x[col].sum())
            lo, hi = wilson(k, n)
            rows.append({"segment": g, "step_order": order, "step": label, "sessions": k, "rate_of_sessions": k / n,
                         "rate_low": float(lo), "rate_high": float(hi), "step_conversion": k / prev if prev else np.nan,
                         "base_sessions": n})
            prev = k
    return pd.DataFrame(rows)


def diagnostic() -> tuple[dict, dict]:
    s, o = D.sessions(), D.orders()
    m, t = {}, {}
    t["funnel"] = _funnel(s, None).assign(dimension="All")
    t["funnel_device"] = _funnel(s, "device_category").assign(dimension="Device")
    s2 = s.assign(user_type=np.where(s.is_new_user, "New user", "Returning user"))
    t["funnel_user_type"] = _funnel(s2, "user_type").assign(dimension="User type")

    f = t["funnel"]
    biggest = f.iloc[1:].loc[f.iloc[1:].step_conversion.idxmin()]
    m["funnel_weakest_step"] = biggest.step
    m["funnel_weakest_step_conversion"] = float(biggest.step_conversion)
    m["funnel_step_conversion"] = {r.step: float(r.step_conversion) for r in f.itertuples()}
    # tracking gaps: purchases whose session has no tracked checkout / cart event
    m["purchase_sessions"] = int(s.f_purchase.sum())
    m["purchase_sessions_without_checkout_share"] = float((s.f_purchase & ~s.f_begin_checkout).sum() / s.f_purchase.sum())
    m["purchase_sessions_without_add_to_cart_share"] = float((s.f_purchase & ~s.f_add_to_cart).sum() / s.f_purchase.sum())
    m["checkout_sessions_with_payment_info_share"] = float((s.f_begin_checkout & s.f_add_payment_info).sum() / s.f_begin_checkout.sum())
    # user-level cart abandonment (day grain): users who added to cart, and bought within 7 days
    ud = D.user_daily()
    first_cart = ud[ud.add_to_carts > 0].groupby("user_pseudo_id").activity_date.min().rename("cart_date")
    buys = ud[ud.orders > 0][["user_pseudo_id", "activity_date"]].merge(first_cart, on="user_pseudo_id")
    won = buys[(buys.activity_date >= buys.cart_date) & (buys.activity_date <= buys.cart_date + pd.Timedelta(days=7))].user_pseudo_id.nunique()
    m["cart_users"] = int(len(first_cart))
    m["cart_users_bought_within_7d"] = float(won / len(first_cart))

    # device: is mobile really worse? (two-proportion test on purchase sessions)
    dev = s.groupby("device_category").f_purchase.agg(["sum", "size"])
    m["mobile_vs_desktop"] = two_prop(dev.loc["mobile", "sum"], dev.loc["mobile", "size"], dev.loc["desktop", "sum"], dev.loc["desktop", "size"])
    ut = s2.groupby("user_type").f_purchase.agg(["sum", "size"])
    m["returning_vs_new"] = two_prop(ut.loc["Returning user", "sum"], ut.loc["Returning user", "size"], ut.loc["New user", "sum"], ut.loc["New user", "size"])

    # channel quality (clean channel grouping)
    sc = s[s.session_date <= D.REVENUE_END]
    ch = sc.groupby("channel").agg(sessions=("session_key", "size"), engaged_rate=("is_engaged", "mean"),
                                   purchase_sessions=("f_purchase", "sum"), revenue_usd=("revenue_usd", "sum"),
                                   new_user_share=("is_new_user", "mean")).reset_index()
    ch["conversion_rate"] = ch.purchase_sessions / ch.sessions
    lo, hi = wilson(ch.purchase_sessions, ch.sessions)
    ch["cr_low"], ch["cr_high"] = lo, hi
    ch["revenue_per_session"] = ch.revenue_usd / ch.sessions
    ch["revenue_share"] = ch.revenue_usd / ch.revenue_usd.sum()
    ch["session_share"] = ch.sessions / ch.sessions.sum()
    ch = ch.sort_values("revenue_usd", ascending=False).reset_index(drop=True)
    t["channels"] = ch
    get = ch.set_index("channel")
    m["internal_referral_revenue_share"] = float(get.loc["Internal referral", "revenue_share"])
    m["internal_referral_session_share"] = float(get.loc["Internal referral", "session_share"])
    m["unassigned_session_share"] = float((s.channel == "Unassigned").mean())
    m["unassigned_purchase_sessions"] = int(s.loc[s.channel == "Unassigned", "f_purchase"].sum())

    # holiday periods: more traffic, or better traffic?
    per = descriptive_periods = None  # noqa: F841 (kept simple: recomputed below)
    rows = []
    for name, (a, b) in D.PERIODS.items():
        x = s[(s.session_date >= a) & (s.session_date <= b)]
        rows.append((name, int(x.f_purchase.sum()), len(x)))
    pre, peak = rows[0], rows[1]
    m["peak_vs_prepeak_conversion"] = two_prop(peak[1], peak[2], pre[1], pre[2])

    # weekly acquisition cohorts: share of users active again in week k
    first = s.groupby("user_pseudo_id").session_date.min().rename("first_date")
    x = s[["user_pseudo_id", "session_date"]].merge(first, on="user_pseudo_id")
    x["cohort_week"] = x.first_date - pd.to_timedelta(x.first_date.dt.weekday, unit="D")
    x["week_n"] = ((x.session_date - x.cohort_week).dt.days // 7).astype(int)
    size = x.drop_duplicates("user_pseudo_id").groupby("cohort_week").size()
    act = x.drop_duplicates(["user_pseudo_id", "week_n"]).groupby(["cohort_week", "week_n"]).size().rename("active_users").reset_index()
    act["cohort_users"] = act.cohort_week.map(size)
    act["retention"] = act.active_users / act.cohort_users
    max_week = ((D.END - act.cohort_week).dt.days // 7)
    act = act[act.week_n <= max_week].reset_index(drop=True)
    t["cohort_retention"] = act
    w1 = act[act.week_n == 1]
    m["week1_retention_mean"] = float((w1.active_users.sum() / w1.cohort_users.sum()))

    # repeat purchase
    per_user = o.groupby("user_pseudo_id").agg(orders=("order_id", "size"), first=("order_ts", "min"), last=("order_ts", "max"))
    m["repeat_buyer_rate"] = float((per_user.orders >= 2).mean())
    m["repeat_buyer_order_share"] = float(per_user.loc[per_user.orders >= 2, "orders"].sum() / per_user.orders.sum())
    days = o.assign(d=o.order_date.dt.normalize()).groupby("user_pseudo_id").d.nunique()
    m["repeat_buyer_rate_distinct_days"] = float((days >= 2).mean())
    m["same_day_multi_order_buyers"] = int(((per_user.orders >= 2) & (days == 1)).sum())

    # checkout details
    oc = o[o.revenue_complete]
    m["coupon_order_share"] = float(oc.coupon.notna().mean())
    m["aov_with_coupon"], m["aov_without_coupon"] = float(oc[oc.coupon.notna()].revenue_usd.mean()), float(oc[oc.coupon.isna()].revenue_usd.mean())
    m["zero_revenue_orders_after_window"] = float((o.loc[~o.revenue_complete, "revenue_usd"] == 0).mean())
    return m, t
