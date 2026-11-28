"""Level 4 (DS): multi-touch channel attribution - rule-based models vs a first-order Markov chain.

A journey is a user's sessions in time order, each labelled with its (cleaned) channel, up to and
including the first purchase session (converting) or all sessions (not converting).
Credit is given for first orders only (one conversion per user) and for their revenue.

Two views are reported, because the data has a known flaw:
- 'as tracked'          - Internal referral is treated as a channel, as GA4 reports it;
- 'internal removed'    - Internal referral touches are re-labelled with the user's previous real channel
                          (or Direct when there is none): they are the store's own pages, not a marketing
                          channel, so credit flows back to the channels that actually brought the user.
Markov removal effect: the share of conversions lost if a channel is removed from all journeys,
normalised to sum to 1 - it credits channels that *assist* as well as those that close.
"""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from .. import data as D

START, CONV, NULL = "(start)", "(conversion)", "(null)"


def journeys(drop_internal: bool) -> pd.DataFrame:
    s = D.sessions()[["user_pseudo_id", "session_start_ts", "channel", "f_purchase", "revenue_usd", "session_date"]]
    s = s.sort_values(["user_pseudo_id", "session_start_ts"])
    if drop_internal:
        # an Internal referral touch is the store's own page: it continues the previous touch.
        # Re-label it with the user's previous real channel; with none before it, treat it as Direct.
        ch = s.channel.mask(s.channel == "Internal referral")
        s = s.assign(channel=ch.groupby(s.user_pseudo_id).ffill().fillna("Direct"))
    first_buy = s[s.f_purchase].groupby("user_pseudo_id").session_start_ts.min().rename("buy_ts")
    s = s.merge(first_buy, on="user_pseudo_id", how="left")
    s = s[s.buy_ts.isna() | (s.session_start_ts <= s.buy_ts)]
    rev = s[s.session_start_ts == s.buy_ts].groupby("user_pseudo_id").agg(revenue=("revenue_usd", "sum"),
                                                                         buy_date=("session_date", "first"))
    j = s.groupby("user_pseudo_id").channel.apply(tuple).rename("path").to_frame().join(rev)
    j["converted"] = j.buy_date.notna()
    j.loc[j.buy_date > D.REVENUE_END, "revenue"] = np.nan   # revenue not recorded at the end
    j["revenue"] = j.revenue.fillna(0.0)
    return j


def rule_based(j: pd.DataFrame) -> pd.DataFrame:
    conv = j[j.converted]
    credit = {m: defaultdict(float) for m in ["Last click", "First click", "Linear", "Position-based (40/20/40)"]}
    rcredit = {m: defaultdict(float) for m in credit}
    for path, r in zip(conv.path, conv.revenue):
        n = len(path)
        w = {"Last click": [0] * (n - 1) + [1], "First click": [1] + [0] * (n - 1), "Linear": [1 / n] * n}
        if n == 1:
            w["Position-based (40/20/40)"] = [1.0]
        elif n == 2:
            w["Position-based (40/20/40)"] = [0.5, 0.5]
        else:
            w["Position-based (40/20/40)"] = [0.4] + [0.2 / (n - 2)] * (n - 2) + [0.4]
        for model, ws in w.items():
            for ch, x in zip(path, ws):
                credit[model][ch] += x
                rcredit[model][ch] += x * r
    rows = [{"model": m, "channel": ch, "conversions": v, "revenue_usd": rcredit[m][ch]} for m in credit for ch, v in credit[m].items()]
    return pd.DataFrame(rows)


def _conversion_prob(trans: dict[str, Counter], removed: str | None = None) -> float:
    states = sorted({s for s in trans} | {t for c in trans.values() for t in c} - {CONV, NULL})
    idx = {s: i for i, s in enumerate(states)}
    n = len(states)
    Q = np.zeros((n, n))
    R = np.zeros(n)                                     # probability of absorbing into conversion
    for s, c in trans.items():
        tot = sum(c.values())
        for t, k in c.items():
            if t == CONV:
                R[idx[s]] += k / tot
            elif t == NULL:
                continue
            elif t == removed:                          # removed channel -> journey dies (null)
                continue
            else:
                Q[idx[s], idx[t]] += k / tot
    if removed is not None and removed in idx:          # nobody can be in the removed state
        Q[:, idx[removed]] = 0
        Q[idx[removed], :] = 0
        R[idx[removed]] = 0
    absorb = np.linalg.solve(np.eye(n) - Q, R)
    return float(absorb[idx[START]])


def markov(j: pd.DataFrame) -> pd.DataFrame:
    trans: dict[str, Counter] = defaultdict(Counter)
    for path, conv in zip(j.path, j.converted):
        seq = [START, *path, CONV if conv else NULL]
        for a, b in zip(seq[:-1], seq[1:]):
            trans[a][b] += 1
    base = _conversion_prob(trans)
    channels = sorted({c for p in j.path for c in p})
    eff = {c: 1 - _conversion_prob(trans, c) / base for c in channels}
    tot = sum(eff.values())
    convs, rev = j.converted.sum(), j.revenue.sum()
    return pd.DataFrame([{"model": "Markov chain (data-driven)", "channel": c, "removal_effect": e,
                          "conversions": e / tot * convs, "revenue_usd": e / tot * rev} for c, e in eff.items()])


def run() -> tuple[dict, dict]:
    out, m = [], {}
    for view, drop in [("as tracked", False), ("internal removed", True)]:
        j = journeys(drop)
        t = pd.concat([rule_based(j), markov(j)], ignore_index=True).assign(view=view)
        t["conversion_share"] = t.conversions / t.groupby("model").conversions.transform("sum")
        out.append(t)
        m[view] = {"journeys": int(len(j)), "converting_journeys": int(j.converted.sum()),
                   "multi_touch_share_of_conversions": float((j[j.converted].path.str.len() > 1).mean()),
                   "mean_touches_to_convert": float(j[j.converted].path.str.len().mean())}
    t = pd.concat(out, ignore_index=True)
    ir = t[t.view == "internal removed"].pivot_table(index="channel", columns="model", values="conversion_share")
    m["markov_vs_last_click_internal_removed"] = {
        c: {"last_click": float(ir.loc[c, "Last click"]), "markov": float(ir.loc[c, "Markov chain (data-driven)"])}
        for c in ir.index if c not in ("Other",)}
    tr = t[(t.view == "as tracked") & (t.model == "Last click")].set_index("channel")
    m["last_click_internal_referral_share_as_tracked"] = float(tr.loc["Internal referral", "conversion_share"])
    return m, {"attribution": t}
