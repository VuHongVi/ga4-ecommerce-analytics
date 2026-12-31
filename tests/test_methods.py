"""Unit tests for the methods, on small known-answer inputs (no BigQuery, no marts needed)."""
import numpy as np
import pandas as pd
import pytest

from ga4shop import analysis as A
from ga4shop import prescriptive as P
from ga4shop.bq import render
from ga4shop.models import attribution as AT
from ga4shop.models import propensity as PR


def test_wilson_contains_rate():
    lo, hi = A.wilson(30, 1000)
    assert lo < 0.03 < hi and 0 <= lo and hi <= 1


def test_two_prop_sign_and_ci():
    r = A.two_prop(60, 1000, 30, 1000)
    assert r["diff"] == pytest.approx(0.03)
    assert r["ci_low"] < r["diff"] < r["ci_high"] and r["p_value"] < 0.01


def test_sample_size_matches_textbook():
    # classic example: 10% -> 12%, alpha .05, power .8 -> about 3,840 per arm
    assert 3800 <= P.sample_size(0.10, 0.12) <= 3900
    assert P.mde_for_n(0.10, P.sample_size(0.10, 0.12)) == pytest.approx(0.02, abs=1e-3)


def test_render_placeholders():
    cfg = {"bigquery": {"project_id": "p", "dataset": "d", "source_table": "a.b.c_*"}}
    assert render("select * from `{{source_table}}` join `{{dataset}}.t`", cfg) == "select * from `a.b.c_*` join `p.d.t`"
    with pytest.raises(KeyError):
        render("{{unknown}}", cfg)


def _journeys(paths, conv, rev=None):
    rev = rev or [10.0 if c else 0.0 for c in conv]
    return pd.DataFrame({"path": paths, "converted": conv, "revenue": rev})


def test_rule_based_credit_sums_to_conversions():
    j = _journeys([("A", "B"), ("B",), ("A", "C", "B")], [True, True, False])
    r = AT.rule_based(j)
    for _, g in r.groupby("model"):
        assert g.conversions.sum() == pytest.approx(2)
    last = r[r.model == "Last click"].set_index("channel").conversions
    assert last["B"] == pytest.approx(2)
    assert last.get("A", 0) == 0


def test_markov_credits_the_assisting_channel():
    # A only ever assists (never the last touch): last click gives it nothing, Markov must give it credit.
    j = _journeys([("A", "B")] * 50 + [("B",)] * 50 + [("A",)] * 50, [True] * 50 + [False] * 100)
    mk = AT.markov(j).set_index("channel")
    last = AT.rule_based(j).query("model == 'Last click'").set_index("channel").conversions
    assert last.get("A", 0) == 0
    assert mk.loc["A", "conversions"] > 0
    # first-order chain, worked by hand: P(convert) = 1/3, removing A -> 1/6, removing B -> 0
    assert mk.loc["A", "removal_effect"] == pytest.approx(0.5)
    assert mk.loc["B", "removal_effect"] == pytest.approx(1.0)
    assert mk.conversions.sum() == pytest.approx(50)


def test_snapshot_features_do_not_leak_the_future():
    ud = pd.DataFrame({
        "user_pseudo_id": ["u", "u", "u"], "activity_date": pd.to_datetime(["2020-12-01", "2020-12-10", "2020-12-12"]),
        "sessions": [1, 2, 1], "engaged_sessions": [1, 2, 1], "page_views": [3, 5, 2], "engagement_sec": [60, 120, 30],
        "item_views": [1, 4, 2], "add_to_carts": [0, 1, 0], "checkout_sessions": [0, 1, 0], "searches": [0, 0, 0],
        "promo_clicks": [0, 0, 0], "orders": [0, 0, 1], "revenue_usd": [0, 0, 50], "device_category": ["desktop"] * 3,
        "channel_group": ["Direct"] * 3, "country": ["US"] * 3})
    f = PR.snapshot_features(ud, pd.Timestamp("2020-12-10")).iloc[0]
    assert f.sessions_28 == 3 and f.orders_before == 0       # the Dec 12 order is not a feature...
    assert f.label == 1                                       # ...it is the label
    assert f.days_since_last_visit == 0 and f.days_since_last_order == 999


def test_propensity_evaluate_perfect_ranking():
    y = np.array([0] * 90 + [1] * 10)
    p = np.linspace(0, 1, 100)
    r = PR.evaluate(y, p)
    assert r["top10_recall"] == 1 and r["roc_auc"] == 1 and r["top10_lift"] == pytest.approx(10)


def test_recall_gain_ignores_float_noise_in_tied_scores():
    rng = np.random.default_rng(0)
    users, y = pd.Series(rng.integers(0, 300, 1000)), (rng.random(1000) < 0.2).astype(int)
    model, rule = rng.random(1000), rng.integers(0, 4, 1000) / 3
    noisy = rule + rng.normal(0, 1e-15, 1000)
    assert PR.recall_gain(users, y, model, rule, draws=50) == PR.recall_gain(users, y, model, noisy, draws=50)
