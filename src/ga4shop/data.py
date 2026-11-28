"""Load the marts and apply the analysis rules every module shares.

Three data-quality findings shape these rules (see results/data_quality.csv and the README):
1. Revenue stops being recorded on 2021-01-26 (most orders from then on have $0 revenue and no units).
   Orders are still counted to 2021-01-31; revenue metrics use the window ending REVENUE_END.
2. Self-referral: `shop.googlemerchandisestore.com` (and the bare domain) appear as *referral* sources.
   These are the store's own pages (sign-in, basket, payment returns), not partner sites, so they are
   split out of Referral into 'Internal referral'.
3. A quarter of sessions carry no source/medium at all ('Unassigned') and almost never convert.
   They are kept in totals but shown separately in channel analysis.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MARTS = ROOT / "data" / "marts"
RESULTS = ROOT / "results"

START = pd.Timestamp("2020-11-01")
END = pd.Timestamp("2021-01-31")
REVENUE_END = pd.Timestamp("2021-01-25")
PERIODS = {  # holiday season split used in the diagnostic level
    "Pre-peak (Nov 1-22)": (pd.Timestamp("2020-11-01"), pd.Timestamp("2020-11-22")),
    "Peak (Nov 23-Dec 20)": (pd.Timestamp("2020-11-23"), pd.Timestamp("2020-12-20")),
    "Post-peak (Dec 21-Jan 25)": (pd.Timestamp("2020-12-21"), pd.Timestamp("2021-01-25")),
}
SELF_REFERRAL = r"(?:^|\.)googlemerchandisestore\.com$"


def clean_channel(df: pd.DataFrame) -> pd.Series:
    self_ref = df["medium"].eq("referral") & df["source"].fillna("").str.contains(SELF_REFERRAL, regex=True)
    return df["channel_group"].mask(self_ref, "Internal referral")


@lru_cache(maxsize=None)
def sessions() -> pd.DataFrame:
    s = pd.read_parquet(MARTS / "int_sessions.parquet")
    s["channel"] = clean_channel(s)
    s["period"] = period_of(s["session_date"])
    for c in [c for c in s.columns if c.startswith("f_")]:
        s[c] = s[c].fillna(False).astype(bool)  # NULL timestamp comparisons -> not reached
    # funnel end step: purchase in a session that also reached checkout (ordered steps before it)
    s["f_checkout_purchase"] = s["f_begin_checkout"] & s["f_purchase"]
    s["is_new_user"] = s["is_new_user"].astype(bool)
    s["is_engaged"] = s["is_engaged"].astype(int)
    return s


@lru_cache(maxsize=None)
def orders() -> pd.DataFrame:
    o = pd.read_parquet(MARTS / "int_orders.parquet")
    o["revenue_complete"] = o["order_date"] <= REVENUE_END
    o["period"] = period_of(o["order_date"])
    return o


@lru_cache(maxsize=None)
def order_items() -> pd.DataFrame:
    i = pd.read_parquet(MARTS / "stg_order_items.parquet")
    o = orders()[["order_id", "order_date"]]
    i = i.merge(o, on="order_id", how="left")
    i["item_category"] = i["item_category"].fillna("(not set)")
    return i


@lru_cache(maxsize=None)
def user_daily() -> pd.DataFrame:
    return pd.read_parquet(MARTS / "mart_user_daily.parquet")


@lru_cache(maxsize=None)
def daily() -> pd.DataFrame:
    d = pd.read_parquet(MARTS / "mart_daily_kpis.parquet").sort_values("date").reset_index(drop=True)
    d.loc[d["date"] > REVENUE_END, "revenue_usd"] = float("nan")  # not recorded, not zero
    return d


def period_of(dates: pd.Series) -> pd.Series:
    out = pd.Series(pd.NA, index=dates.index, dtype="object")
    for name, (a, b) in PERIODS.items():
        out[(dates >= a) & (dates <= b)] = name
    return out
