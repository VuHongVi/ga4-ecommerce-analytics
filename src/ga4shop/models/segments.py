"""Level 4 (DS): who are the customers, and what sells together?

1. RFM segmentation of buyers (as of the end of the window).
2. Behavioural clustering (k-means) of engaged visitors, k chosen by silhouette on a sample.
3. Market-basket analysis: item pairs bought in the same order, with support, confidence and lift.
"""
from __future__ import annotations

from collections import Counter
from itertools import combinations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from .. import data as D

RFM_SEGMENTS = [  # (name, rule on R/F/M scores 1-5), first match wins
    ("Champions", lambda r, f, m: (r >= 4) & (f >= 4) & (m >= 4)),
    ("Loyal", lambda r, f, m: (f >= 4)),
    ("Big spenders", lambda r, f, m: (m == 5) & (r >= 3)),
    ("Recent first-timers", lambda r, f, m: (r >= 4) & (f == 1)),
    ("Need attention", lambda r, f, m: (r == 3)),
    ("At risk (spent well)", lambda r, f, m: (r <= 2) & (m >= 4)),
    ("Hibernating", lambda r, f, m: r <= 2),
]


def rfm() -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    o = D.orders()
    g = o.groupby("user_pseudo_id").agg(last=("order_date", "max"), frequency=("order_id", "size"),
                                         monetary=("revenue_usd", lambda x: x[o.loc[x.index, "revenue_complete"]].sum()))
    g["recency_days"] = (D.END - g["last"]).dt.days
    # recency and monetary: quintile scores (rank first to break ties)
    g["R"] = pd.qcut(g.recency_days.rank(method="first", ascending=False), 5, labels=False) + 1
    g["M"] = pd.qcut(g.monetary.rank(method="first"), 5, labels=False) + 1
    # frequency: most buyers have one order in three months, so quintiles would rank arbitrary ties;
    # score the order count instead (1 order -> 1, 2 -> 4, 3+ -> 5)
    g["F"] = np.select([g.frequency >= 3, g.frequency == 2], [5, 4], 1)
    seg = pd.Series("Others", index=g.index)
    for name, rule in reversed(RFM_SEGMENTS):
        seg[rule(g.R, g.F, g.M)] = name
    g["segment"] = seg
    t = g.groupby("segment").agg(buyers=("frequency", "size"), avg_recency_days=("recency_days", "mean"),
                                 avg_orders=("frequency", "mean"), revenue_usd=("monetary", "sum"),
                                 avg_revenue=("monetary", "mean")).reset_index()
    t["buyer_share"] = t.buyers / t.buyers.sum()
    t["revenue_share"] = t.revenue_usd / t.revenue_usd.sum()
    t = t.sort_values("revenue_usd", ascending=False).reset_index(drop=True)
    m = {"buyers": int(len(g)), "segments": {r.segment: {"buyers": int(r.buyers), "revenue_share": float(r.revenue_share)}
                                            for r in t.itertuples()}}
    return m, t, g.reset_index()[["user_pseudo_id", "R", "F", "M", "segment"]]


def behaviour_clusters(sample: int = 20_000, seed: int = 7) -> tuple[dict, pd.DataFrame]:
    s = D.sessions()
    u = s.groupby("user_pseudo_id").agg(sessions=("session_key", "size"), engaged=("is_engaged", "sum"),
                                         page_views=("page_views", "sum"), engagement_min=("engagement_sec", lambda x: x.sum() / 60),
                                         item_views=("item_views", "sum"), carts=("add_to_carts", "sum"),
                                         searches=("searches", "sum"), purchases=("f_purchase", "sum"),
                                         revenue=("revenue_usd", "sum"))
    u = u[u.engaged > 0]
    feats = ["sessions", "page_views", "engagement_min", "item_views", "carts", "searches"]
    X = StandardScaler().fit_transform(np.log1p(u[feats]))
    rng = np.random.RandomState(seed)
    idx = rng.choice(len(X), size=min(sample, len(X)), replace=False)
    sil = {}
    for k in range(3, 8):
        km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X[idx])
        sil[k] = float(silhouette_score(X[idx], km.labels_))
    k = max(sil, key=sil.get)
    km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X)
    u["cluster"] = km.labels_
    prof = u.groupby("cluster").agg(users=("sessions", "size"), **{f"avg_{c}": (c, "mean") for c in feats},
                                    buyer_rate=("purchases", lambda x: (x > 0).mean()), revenue_usd=("revenue", "sum")).reset_index()
    prof["user_share"] = prof.users / prof.users.sum()
    prof["revenue_share"] = prof.revenue_usd / prof.revenue_usd.sum()
    prof["name"] = _name_clusters(prof)
    prof = prof.sort_values("buyer_rate", ascending=False).reset_index(drop=True)
    m = {"k": k, "silhouette": sil, "clusters": {r.name: {"users": int(r.users), "buyer_rate": float(r.buyer_rate),
                                                         "revenue_share": float(r.revenue_share)} for r in prof.itertuples()}}
    return m, prof


def _name_clusters(p: pd.DataFrame) -> list[str]:
    """Readable names from the profile, by rank so they stay valid if k changes."""
    q = p.set_index("cluster")
    names = {q.buyer_rate.idxmax(): "Shoppers (cart & buy)"}
    rest = q.drop(index=list(names))
    names[rest.avg_page_views.idxmin()] = "One-page visitors"
    rest = rest.drop(index=rest.avg_page_views.idxmin())
    if len(rest):
        names[rest.avg_searches.idxmax()] = "Searchers"
        rest = rest.drop(index=rest.avg_searches.idxmax())
    for i, c in enumerate(rest.sort_values("buyer_rate", ascending=False).index, 1):
        names[c] = "Returning browsers" if i == 1 else f"Browsers {i}"
    return [names[c] for c in p.cluster]


def basket(min_orders: int = 15) -> tuple[dict, pd.DataFrame]:
    i = D.order_items()
    lines = i.groupby("order_id").item_name.apply(lambda x: sorted(set(x)))
    n_orders = len(lines)
    multi = lines[lines.str.len() >= 2]
    item_cnt = Counter(it for items in lines for it in items)
    pair_cnt = Counter(p for items in multi for p in combinations(items, 2))
    rows = []
    for (a, b), n in pair_cnt.items():
        if n < min_orders:
            continue
        sa, sb, sab = item_cnt[a] / n_orders, item_cnt[b] / n_orders, n / n_orders
        for x, y, sx in [(a, b, sa), (b, a, sb)]:
            rows.append({"antecedent": x, "consequent": y, "orders_together": n, "support": sab,
                         "confidence": sab / sx, "lift": sab / (sa * sb)})
    r = pd.DataFrame(rows).sort_values(["lift", "orders_together"], ascending=False).reset_index(drop=True)
    cat = i.drop_duplicates("item_name").set_index("item_name").item_category
    r["antecedent_category"], r["consequent_category"] = r.antecedent.map(cat), r.consequent.map(cat)
    # Colour / city variants of one product (pens, campus mugs) are bundles, not cross-sell. Two items
    # are the same product type when they share the first two words or the last word of the name.
    # Category labels are inconsistent in this export (the same pen sits in several), so they are not used.
    def same_type(a: str, b: str) -> bool:
        wa, wb = a.split(), b.split()
        return wa[:2] == wb[:2] or wa[-1] == wb[-1]
    r["variant_pair"] = [same_type(a, b) for a, b in zip(r.antecedent, r.consequent)]
    r["cross_category"] = r.antecedent_category != r.consequent_category
    m = {"orders": int(n_orders), "multi_item_order_share": float(len(multi) / n_orders),
         "rules": int(len(r)), "min_orders_together": min_orders}
    m["variant_rule_share"] = float(r.variant_pair.mean()) if len(r) else 0.0
    xs = r[~r.variant_pair]
    m["cross_sell_rules"] = int(len(xs))
    if len(xs):
        top = xs.sort_values(["lift", "orders_together"], ascending=False).iloc[0]
        m["top_rule"] = {"antecedent": top.antecedent, "consequent": top.consequent, "lift": float(top.lift),
                         "confidence": float(top.confidence), "orders_together": int(top.orders_together)}
    return m, r




def run() -> tuple[dict, dict]:
    m_rfm, t_rfm, _ = rfm()
    m_cl, t_cl = behaviour_clusters()
    m_bk, t_bk = basket()
    return {"rfm": m_rfm, "clusters": m_cl, "basket": m_bk}, {"rfm_segments": t_rfm, "behaviour_clusters": t_cl,
                                                              "basket_rules": t_bk}
