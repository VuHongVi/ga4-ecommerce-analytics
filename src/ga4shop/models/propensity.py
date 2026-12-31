"""Level 3 (DS): which active users will place an order in the next 14 days?

Design
- Weekly snapshots t (end of day). Population: users with any activity in the 28 days up to t.
- Features use activity on or before t only; label = an order on t+1 .. t+14.
- Time-based split: train on snapshots whose label window ends before the first test snapshot,
  test on the January snapshots (post-holiday) - the hardest, most honest setting.
- Model choice: on the last training snapshot, fitted on snapshots whose labels end before it. The January
  weeks are only used once, to report the result.
- Candidates: a hand-written rule (what a marketer would do without a model), logistic regression,
  gradient boosting (HistGradientBoosting). Metrics suited to a ~1-3% positive rate: PR-AUC, lift and
  recall in the top decile, Brier score and a calibration table.
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from .. import data as D

HORIZON = 14
LOOKBACK = 28
SNAPSHOTS = pd.date_range("2020-11-15", "2021-01-17", freq="7D")
TEST_START = pd.Timestamp("2021-01-03")
MODEL_DIR = D.ROOT / "models"
COUNT_FEATURES = ["sessions_28", "sessions_7", "active_days_28", "engaged_sessions_28", "page_views_28",
                  "engagement_min_28", "item_views_28", "item_views_7", "add_to_carts_28", "add_to_carts_7",
                  "checkout_sessions_28", "searches_28", "promo_clicks_28", "orders_before", "revenue_before"]
RECENCY_FEATURES = ["days_since_last_visit", "days_since_first_visit", "days_since_last_order"]
CATEGORICAL = ["device_category", "last_channel"]
FEATURES = COUNT_FEATURES + RECENCY_FEATURES + CATEGORICAL


def snapshot_features(ud: pd.DataFrame, t: pd.Timestamp, with_label: bool = True) -> pd.DataFrame:
    hist = ud[ud.activity_date <= t]
    active = hist[hist.activity_date > t - pd.Timedelta(days=LOOKBACK)]
    users = active.user_pseudo_id.unique()
    h = hist[hist.user_pseudo_id.isin(users)]
    w28 = h[h.activity_date > t - pd.Timedelta(days=LOOKBACK)]
    w7 = h[h.activity_date > t - pd.Timedelta(days=7)]
    g28 = w28.groupby("user_pseudo_id")
    f = pd.DataFrame({
        "sessions_28": g28.sessions.sum(), "active_days_28": g28.size(),
        "engaged_sessions_28": g28.engaged_sessions.sum(), "page_views_28": g28.page_views.sum(),
        "engagement_min_28": g28.engagement_sec.sum() / 60, "item_views_28": g28.item_views.sum(),
        "add_to_carts_28": g28.add_to_carts.sum(), "checkout_sessions_28": g28.checkout_sessions.sum(),
        "searches_28": g28.searches.sum(), "promo_clicks_28": g28.promo_clicks.sum(),
    })
    g7 = w7.groupby("user_pseudo_id")
    f["sessions_7"] = g7.sessions.sum()
    f["item_views_7"] = g7.item_views.sum()
    f["add_to_carts_7"] = g7.add_to_carts.sum()
    gh = h.groupby("user_pseudo_id")
    f["orders_before"] = gh.orders.sum()
    f["revenue_before"] = gh.revenue_usd.sum()
    f["days_since_last_visit"] = (t - gh.activity_date.max()).dt.days
    f["days_since_first_visit"] = (t - gh.activity_date.min()).dt.days
    last_order = h[h.orders > 0].groupby("user_pseudo_id").activity_date.max()
    f["days_since_last_order"] = (t - last_order).dt.days.reindex(f.index).fillna(999)
    last = h.sort_values("activity_date").groupby("user_pseudo_id").last()
    f["device_category"] = last.device_category
    f["last_channel"] = last.channel_group
    f = f.fillna({c: 0 for c in COUNT_FEATURES})
    f["snapshot"] = t
    if with_label:
        fut = ud[(ud.activity_date > t) & (ud.activity_date <= t + pd.Timedelta(days=HORIZON)) & (ud.orders > 0)]
        f["label"] = f.index.isin(fut.user_pseudo_id.unique()).astype(int)
    return f.reset_index(names="user_pseudo_id")


def build_dataset() -> pd.DataFrame:
    ud = D.user_daily()
    return pd.concat([snapshot_features(ud, t) for t in SNAPSHOTS], ignore_index=True)


def _preprocess(scale: bool) -> ColumnTransformer:
    num = Pipeline([("log", FunctionTransformer(np.log1p, feature_names_out="one-to-one"))]
                   + ([("scale", StandardScaler())] if scale else []))
    return ColumnTransformer([
        ("num", num, COUNT_FEATURES + RECENCY_FEATURES),
        ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=200, sparse_output=False), CATEGORICAL),
    ])


def candidates() -> dict:
    return {
        "Logistic regression": Pipeline([("prep", _preprocess(True)),
                                         ("clf", LogisticRegression(max_iter=2000, C=0.5))]),
        "Gradient boosting": Pipeline([("prep", _preprocess(False)),
                                       ("clf", HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05,
                                                                              max_leaf_nodes=31, min_samples_leaf=200,
                                                                              l2_regularization=1.0, random_state=7))]),
    }


def rule_score(x: pd.DataFrame) -> np.ndarray:
    """What a CRM team does without a model: recent visitors who carted or checked out, past buyers first."""
    return (3 * (x.checkout_sessions_28 > 0) + 2 * (x.add_to_carts_28 > 0) + 2 * (x.orders_before > 0)
            + (x.item_views_7 > 0) - x.days_since_last_visit / 28).to_numpy()


def evaluate(y: np.ndarray, p: np.ndarray) -> dict:
    order = np.argsort(-p)
    n10 = int(np.ceil(len(p) * 0.1))
    n20 = int(np.ceil(len(p) * 0.2))
    base = y.mean()
    return {
        "roc_auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
        "base_rate": float(base),
        "top10_precision": float(y[order[:n10]].mean()), "top10_lift": float(y[order[:n10]].mean() / base),
        "top10_recall": float(y[order[:n10]].sum() / y.sum()), "top20_recall": float(y[order[:n20]].sum() / y.sum()),
    }


def deciles(y: np.ndarray, p: np.ndarray, calibrated: bool) -> pd.DataFrame:
    df = pd.DataFrame({"y": y, "p": p})
    df["decile"] = 10 - pd.qcut(df.p.rank(method="first"), 10, labels=False)  # 1 = highest score
    g = df.groupby("decile").agg(users=("y", "size"), buyers=("y", "sum"), actual_rate=("y", "mean"),
                                 mean_score=("p", "mean")).reset_index()
    g["share_of_buyers"] = g.buyers / g.buyers.sum()
    g["cum_share_of_buyers"] = g.share_of_buyers.cumsum()
    g["lift"] = g.actual_rate / df.y.mean()
    if not calibrated:
        g["mean_score"] = np.nan
    return g


def choose_model(train: pd.DataFrame) -> tuple[str, dict]:
    """Pick the model by PR-AUC on the last training snapshot, so the test weeks play no part in the choice."""
    last = train.snapshot.max()
    fit, valid = train[train.snapshot + pd.Timedelta(days=HORIZON) <= last], train[train.snapshot == last]
    scores = {name: evaluate(valid.label.to_numpy(), model.fit(fit[FEATURES], fit.label).predict_proba(valid[FEATURES])[:, 1])
              for name, model in candidates().items()}
    best = max(scores, key=lambda name: scores[name]["pr_auc"])
    return best, {"snapshot": str(last.date()), "rows": int(len(valid)), "buyers": int(valid.label.sum()),
                  "pr_auc": {name: s["pr_auc"] for name, s in scores.items()}}


def recall_gain(users: pd.Series, y: np.ndarray, model: np.ndarray, rule: np.ndarray, draws: int = 1000) -> dict:
    """How many more buyers the model finds than the rule, with a 95% interval. Resamples whole users,
    because one user can appear on several snapshots."""
    user = pd.factorize(users)[0]
    # The rule gives many users the same score. Rounding and a stable sort keep their order the same on every machine.
    orders = [np.argsort(-np.round(score, 9), kind="stable") for score in (model, rule)]
    n, rng = user.max() + 1, np.random.default_rng(7)
    gains = {0.1: [], 0.2: []}
    for _ in range(draws):
        weight = np.bincount(rng.integers(0, n, n), minlength=n)[user]
        found = {}
        for i, order in enumerate(orders):
            contacted, buyers = np.cumsum(weight[order]), np.cumsum((weight * y)[order])
            for share in gains:
                cut = min(np.searchsorted(contacted, contacted[-1] * share), len(contacted) - 1)
                found[i, share] = buyers[cut] / buyers[-1]
        for share in gains:
            gains[share].append(found[0, share] - found[1, share])
    out = {}
    for share, values in gains.items():
        low, high = np.percentile(values, [2.5, 97.5])
        out[f"top{share * 100:.0f}"] = {"low": float(low), "high": float(high)}
    return out


def run() -> tuple[dict, dict]:
    ds = build_dataset()
    train = ds[ds.snapshot + pd.Timedelta(days=HORIZON) <= TEST_START]
    test = ds[ds.snapshot >= TEST_START]
    Xtr, ytr, Xte, yte = train[FEATURES], train.label.to_numpy(), test[FEATURES], test.label.to_numpy()
    res, preds = {}, {}
    res["Rule (no model)"] = evaluate(yte, rule_score(Xte))
    preds["Rule (no model)"] = rule_score(Xte)
    fitted = {}
    for name, model in candidates().items():
        model.fit(Xtr, ytr)
        p = model.predict_proba(Xte)[:, 1]
        res[name] = evaluate(yte, p) | {"brier": float(brier_score_loss(yte, p))}
        preds[name], fitted[name] = p, model
    best, validation = choose_model(train)

    # permutation importance (PR-AUC drop) on a stratified test sample, original feature names
    rng = np.random.RandomState(7)
    pos = np.where(yte == 1)[0]
    neg = rng.choice(np.where(yte == 0)[0], size=min(20_000, (yte == 0).sum()), replace=False)
    idx = np.concatenate([pos, neg])
    pi = permutation_importance(fitted[best], Xte.iloc[idx], yte[idx], scoring="average_precision",
                                n_repeats=5, random_state=7)
    imp = pd.DataFrame({"feature": FEATURES, "importance": pi.importances_mean, "std": pi.importances_std}) \
        .sort_values("importance", ascending=False).reset_index(drop=True)

    # final model: refit on all labelled snapshots, score users active at the end of the window
    final = candidates()[best].fit(ds[FEATURES], ds.label.to_numpy())
    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump(final, MODEL_DIR / "propensity_model.joblib")
    latest = snapshot_features(D.user_daily(), D.END, with_label=False)
    latest["score"] = final.predict_proba(latest[FEATURES])[:, 1]
    latest["decile"] = 10 - pd.qcut(latest.score.rank(method="first"), 10, labels=False)
    cuts = latest.groupby("decile").score.min().sort_index()
    meta = {"model": best, "features": FEATURES, "categorical": CATEGORICAL, "horizon_days": HORIZON,
            "lookback_days": LOOKBACK, "trained_on_snapshots": [str(d.date()) for d in SNAPSHOTS],
            "scored_as_of": str(D.END.date()), "decile_min_score": {int(k): float(v) for k, v in cuts.items()},
            "test_metrics": res[best], "base_rate_test": res[best]["base_rate"]}
    (MODEL_DIR / "propensity_model.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    m = {"models": res, "best_model": best, "validation": validation,
         "recall_gain_vs_rule": recall_gain(test.user_pseudo_id, yte, preds[best], preds["Rule (no model)"]),
         "test_buyers": int(test[test.label == 1].user_pseudo_id.nunique()),
         "train_rows": int(len(train)), "test_rows": int(len(test)),
         "train_positive_rate": float(ytr.mean()), "test_positive_rate": float(yte.mean()),
         "latest_scored_users": int(len(latest)),
         "latest_top_decile_mean_score": float(latest[latest.decile == 1].score.mean())}
    comp = pd.DataFrame([{"model": k, **v} for k, v in res.items()])
    dec = deciles(yte, preds[best], calibrated=True).assign(model=best)
    dec_rule = deciles(yte, preds["Rule (no model)"], calibrated=False).assign(model="Rule (no model)")
    by_seg = latest.groupby("decile").agg(users=("score", "size"), mean_score=("score", "mean"),
                                          carted_28=("add_to_carts_28", lambda x: (x > 0).mean()),
                                          past_buyers=("orders_before", lambda x: (x > 0).mean())).reset_index()
    by_seg["expected_buyers"] = by_seg.users * by_seg.mean_score
    return m, {"propensity_model_comparison": comp, "propensity_deciles_test": pd.concat([dec, dec_rule]),
               "propensity_importance": imp, "propensity_latest_deciles": by_seg}
