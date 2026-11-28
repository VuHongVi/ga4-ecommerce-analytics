"""Level 5 (DA / BA): what should the business do, what is it worth, and how would we test it?

Sizing rule (the same as in the other portfolio projects): every figure is computed from observed data.
Where an outcome depends on an effect we cannot observe (a campaign's uplift), we give the value
*per percentage point* of improvement and a test design to measure it - never an invented uplift.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import data as D


def sample_size(p0: float, p1: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Per-arm sample size for a two-sided two-proportion z-test."""
    za, zb = stats.norm.ppf(1 - alpha / 2), stats.norm.ppf(power)
    pbar = (p0 + p1) / 2
    n = (za * np.sqrt(2 * pbar * (1 - pbar)) + zb * np.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) ** 2 / (p1 - p0) ** 2
    return int(np.ceil(n))


def mde_for_n(p0: float, n: int, alpha: float = 0.05, power: float = 0.8) -> float:
    lo, hi = 1e-5, 0.5
    for _ in range(60):
        mid = (lo + hi) / 2
        if sample_size(p0, p0 + mid, alpha, power) > n:
            lo = mid
        else:
            hi = mid
    return hi


def run(m: dict, tables: dict) -> tuple[dict, dict]:
    desc, diag, prop, attr, seg = m["descriptive"], m["diagnostic"], m["propensity"], m["attribution"], m["segments"]
    aov = desc["aov_usd"]
    weeks = (D.END - D.START).days / 7 + 1 / 7
    out, recs = {}, []

    # 1. tracking and attribution hygiene
    lc = tables["attribution"]
    lc = lc[(lc.model == "Last click")].pivot_table(index="channel", columns="view", values="conversion_share")
    recs.append({"rank": 1, "action": "Fix referral exclusions and missing session sources",
                 "owner": "Analytics engineering + marketing", "evidence":
                 f"Internal referral takes {diag['internal_referral_revenue_share']:.0%} of revenue as tracked; "
                 f"{diag['unassigned_session_share']:.0%} of sessions have no source",
                 "value": f"Re-labelled, Organic Search gets {lc.loc['Organic Search', 'internal removed']:.0%} of first orders "
                          f"(vs {lc.loc['Organic Search', 'as tracked']:.0%} as tracked): budget decisions use the right channel credit",
                 "value_usd": np.nan, "how_to_validate": "Add the store domains to the GA4 unwanted-referral list; re-run the data tests a week later"})

    # 2. cart recovery
    cart_users, cart_rate = diag["cart_users"], diag["cart_users_bought_within_7d"]
    per_pp = cart_users * 0.01 * aov
    per_week_cart_users = cart_users / weeks
    n_arm = sample_size(cart_rate, cart_rate + 0.02)
    weeks_needed = 2 * n_arm / per_week_cart_users
    mde_4w = mde_for_n(cart_rate, int(per_week_cart_users * 4 / 2))
    out["cart"] = {"cart_users": cart_users, "bought_within_7d": cart_rate, "usd_per_pp": per_pp,
                   "cart_users_per_week": per_week_cart_users, "n_per_arm_for_2pp": n_arm,
                   "weeks_needed_for_2pp": weeks_needed, "mde_pp_in_4_weeks": mde_4w * 100}
    recs.append({"rank": 2, "action": "Cart-recovery journey (reminder within 24 h of an abandoned cart)",
                 "owner": "CRM", "evidence": f"{cart_users:,} users added to cart; only {cart_rate:.0%} bought within 7 days",
                 "value": f"Each +1 pp of cart-to-purchase = {cart_users * 0.01:,.0f} more buyers, about ${per_pp:,.0f} per quarter at AOV ${aov:,.0f}",
                 "value_usd": per_pp,
                 "how_to_validate": f"A/B with holdout: {n_arm:,} cart users per arm to detect +2 pp "
                                    f"(~{weeks_needed:.0f} weeks at {per_week_cart_users:,.0f} cart users/week); 4 weeks detects +{mde_4w * 100:.1f} pp"})

    # 3. propensity-targeted remarketing
    best = prop["models"][prop["best_model"]]
    rule = prop["models"]["Rule (no model)"]
    dec = tables["propensity_latest_deciles"]
    top = dec[dec.decile == 1].iloc[0]
    out["targeting"] = {"top10_recall": best["top10_recall"], "top20_recall": best["top20_recall"],
                        "rule_top20_recall": rule["top20_recall"], "top10_users_now": int(top.users),
                        "top10_expected_buyers": float(top.expected_buyers)}
    recs.append({"rank": 3, "action": "Score active users weekly; remarket to the top 20% only",
                 "owner": "CRM + data science", "evidence": f"Top 10% of scores held {best['top10_recall']:.0%} of next-14-day buyers "
                 f"(lift {best['top10_lift']:.1f}x); top 20% held {best['top20_recall']:.0%} vs {rule['top20_recall']:.0%} for the rule",
                 "value": f"Contact {int(dec[dec.decile <= 2].users.sum()):,} users instead of {int(dec.users.sum()):,} and still reach "
                          f"about {best['top20_recall']:.0%} of buyers: fewer messages, less discount leakage",
                 "value_usd": np.nan, "how_to_validate": "Random 10% holdout inside the targeted group to measure incremental orders, not just orders"})

    # 4. second purchase
    buyers = seg["rfm"]["buyers"]
    rep = diag["repeat_buyer_rate_distinct_days"]
    per_pp_rep = buyers * 0.01 * aov
    out["repeat"] = {"buyers": buyers, "repeat_rate_distinct_days": rep, "usd_per_pp": per_pp_rep}
    rv = diag["returning_vs_new"]
    recs.append({"rank": 4, "action": "Post-purchase programme for first-time buyers (cross-sell from basket rules)",
                 "owner": "CRM + merchandising", "evidence": f"Returning sessions convert {rv['p1']:.1%} vs {rv['p2']:.1%} for new; "
                 f"only {rep:.1%} of buyers ordered on two different days",
                 "value": f"Each +1 pp of repeat rate = {buyers * 0.01:,.0f} more orders, about ${per_pp_rep:,.0f} at AOV ${aov:,.0f}",
                 "value_usd": per_pp_rep, "how_to_validate": "Cohort test: half of next month's first-time buyers get the programme; compare 60-day repeat rate"})

    # 5. season planning
    recs.append({"rank": 5, "action": "Plan the next peak around conversion, not only traffic",
                 "owner": "Head of e-commerce", "evidence": f"Peak revenue/day was {desc['peak_vs_prepeak_revenue_per_day_change']:+.0%} vs pre-peak; "
                 f"{desc['kpi_tree_share']['Conversion rate']:.0%} of the lift came from conversion rate, {desc['kpi_tree_share']['Traffic (sessions/day)']:.0%} from traffic",
                 "value": f"Peak week starts {desc['peak_week_start']} (${desc['peak_week_revenue']:,.0f}); revenue falls fast after the shipping cut-off",
                 "value_usd": np.nan, "how_to_validate": "Track conversion rate weekly against this season's curve from November"})
    r = pd.DataFrame(recs)
    out["recommendations"] = r.drop(columns="value_usd").to_dict(orient="records")
    return out, {"recommendations": r}
