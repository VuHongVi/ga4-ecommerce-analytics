"""Level 3 (DS): short-term forecast of daily orders and sessions, with a rolling-origin backtest.

Revenue is not forecast directly: it stops being recorded on 2021-01-26, so the last week would teach
the model a false collapse. Orders (counted to 2021-01-31) x recent AOV gives the revenue view.
Candidates: seasonal naive (same weekday last week) and Holt-Winters exponential smoothing with a
damped trend and weekly seasonality. Only 92 days and one holiday season exist, so the horizon is
kept to 14 days and the backtest covers the post-holiday weeks the forecast will live in.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from .. import data as D

H = 7                      # backtest horizon
FORECAST_DAYS = 14
ORIGINS = pd.date_range("2020-12-27", "2021-01-24", freq="7D")   # forecast made at end of these days


def seasonal_naive(y: pd.Series, h: int) -> np.ndarray:
    return np.array([y.iloc[-7 + (i % 7)] for i in range(h)], dtype=float)


def holt_winters(y: pd.Series, h: int, return_model: bool = False):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = ExponentialSmoothing(np.log1p(y.astype(float)), trend="add", damped_trend=True,
                                     seasonal="add", seasonal_periods=7, initialization_method="estimated").fit()
    fc = np.expm1(model.forecast(h))
    return (np.asarray(fc), model) if return_model else np.asarray(fc)


MODELS = {"Seasonal naive": seasonal_naive, "Holt-Winters (damped, weekly)": holt_winters}


def backtest(y: pd.Series) -> pd.DataFrame:
    rows = []
    for o in ORIGINS:
        hist, fut = y[y.index <= o], y[(y.index > o) & (y.index <= o + pd.Timedelta(days=H))]
        for name, f in MODELS.items():
            pred = f(hist, len(fut))
            for d, a, p in zip(fut.index, fut.values, pred):
                rows.append({"origin": o, "date": d, "model": name, "actual": float(a), "forecast": float(p)})
    return pd.DataFrame(rows)


def score(bt: pd.DataFrame) -> pd.DataFrame:
    g = bt.assign(abs_err=(bt.actual - bt.forecast).abs()).groupby("model")
    return pd.DataFrame({"mae": g.abs_err.mean(), "wape": g.abs_err.sum() / g.actual.sum(),
                         "bias": g.apply(lambda x: (x.forecast - x.actual).sum() / x.actual.sum())}).reset_index()


def interval(y: pd.Series, model_fn, h: int, bt: pd.DataFrame, name: str) -> pd.DataFrame:
    """Point forecast + an empirical 80% band from backtest errors by horizon step (honest, model-free)."""
    point = model_fn(y, h)
    b = bt[bt.model == name]
    # pool actual/forecast ratios over all backtest days (5 origins x 7 steps): per-step quantiles from
    # five points each are too noisy, and could even put the point forecast outside its own band
    ratio = (b.actual / b.forecast.replace(0, np.nan)).dropna()
    lo_r, hi_r = min(ratio.quantile(0.1), 1.0), max(ratio.quantile(0.9), 1.0)
    lo, hi = point * lo_r, point * hi_r
    dates = pd.date_range(y.index[-1] + pd.Timedelta(days=1), periods=h)
    return pd.DataFrame({"date": dates, "forecast": point, "low_80": lo, "high_80": hi})


def run() -> tuple[dict, dict]:
    d = D.daily().set_index("date")
    out_m, tables = {}, {}
    hist_rows, fc_rows, bt_rows, sc_rows = [], [], [], []
    for metric in ["orders", "sessions"]:
        y = d[metric].astype(float)
        bt = backtest(y)
        sc = score(bt).assign(metric=metric)
        best = sc.sort_values("wape").iloc[0].model
        fc = interval(y, MODELS[best], FORECAST_DAYS, bt, best).assign(metric=metric, model=best)
        hist_rows.append(pd.DataFrame({"date": y.index, "actual": y.values, "metric": metric}))
        fc_rows.append(fc)
        bt_rows.append(bt.assign(metric=metric))
        sc_rows.append(sc)
        out_m[metric] = {"best_model": best, "wape": float(sc.set_index("model").loc[best, "wape"]),
                         "naive_wape": float(sc.set_index("model").loc["Seasonal naive", "wape"]),
                         "next_14d_total": float(fc.forecast.sum()),
                         "next_14d_low_80": float(fc.low_80.sum()), "next_14d_high_80": float(fc.high_80.sum()),
                         "last_14d_actual": float(y.iloc[-14:].sum())}
    oc = D.orders()
    recent_aov = float(oc[(oc.order_date > D.REVENUE_END - pd.Timedelta(days=28)) & oc.revenue_complete].revenue_usd.mean())
    out_m["recent_aov_usd"] = recent_aov
    out_m["next_14d_revenue_usd"] = out_m["orders"]["next_14d_total"] * recent_aov
    tables["forecast_history"] = pd.concat(hist_rows)
    tables["forecast"] = pd.concat(fc_rows)
    tables["forecast_backtest"] = pd.concat(bt_rows)
    tables["forecast_scores"] = pd.concat(sc_rows)
    return out_m, tables
