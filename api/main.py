"""Propensity scoring API (BE): the CRM tool calls this to decide who gets a remarketing message.

    uvicorn api.main:app --reload            # then open http://127.0.0.1:8000/docs

Endpoints
- GET  /health        liveness + model version
- GET  /model         model card summary: features, horizon, test metrics, decile cut-offs
- POST /score         score up to 10,000 users; returns probability, decile and the recommended action

The model is the artifact written by `python -m ga4shop` (models/propensity_model.joblib). The decile
cut-offs come from the last scoring run, so a decile means the same thing in the API and in Power BI.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

MODEL_DIR = Path(__file__).resolve().parents[1] / "models"
MAX_BATCH = 10_000


class UserFeatures(BaseModel):
    """Activity of one user over the last 28 days (7 days where named), as of the scoring date."""
    user_id: str = Field(..., description="Pseudonymous id, echoed back")
    sessions_28: int = Field(0, ge=0)
    sessions_7: int = Field(0, ge=0)
    active_days_28: int = Field(0, ge=0, le=28)
    engaged_sessions_28: int = Field(0, ge=0)
    page_views_28: int = Field(0, ge=0)
    engagement_min_28: float = Field(0, ge=0)
    item_views_28: int = Field(0, ge=0)
    item_views_7: int = Field(0, ge=0)
    add_to_carts_28: int = Field(0, ge=0)
    add_to_carts_7: int = Field(0, ge=0)
    checkout_sessions_28: int = Field(0, ge=0)
    searches_28: int = Field(0, ge=0)
    promo_clicks_28: int = Field(0, ge=0)
    orders_before: int = Field(0, ge=0)
    revenue_before: float = Field(0, ge=0)
    days_since_last_visit: int = Field(..., ge=0)
    days_since_first_visit: int = Field(..., ge=0)
    days_since_last_order: int = Field(999, ge=0, description="999 = never ordered")
    device_category: Literal["desktop", "mobile", "tablet"] = "desktop"
    last_channel: str = "Organic Search"


class ScoreRequest(BaseModel):
    users: list[UserFeatures] = Field(..., min_length=1)


class UserScore(BaseModel):
    user_id: str
    probability: float
    decile: int
    action: Literal["remarket", "cart reminder", "no action"]


class ScoreResponse(BaseModel):
    model_version: str
    scores: list[UserScore]


@lru_cache(maxsize=1)
def load():
    meta = json.loads((MODEL_DIR / "propensity_model.json").read_text(encoding="utf-8"))
    path = MODEL_DIR / "propensity_model.joblib"
    model = joblib.load(path)
    version = hashlib.sha1(path.read_bytes()).hexdigest()[:10]
    cuts = sorted(((int(k), v) for k, v in meta["decile_min_score"].items()), key=lambda kv: kv[0])
    return model, meta, version, cuts


def decile_of(p: float, cuts: list[tuple[int, float]]) -> int:
    for d, lo in cuts:                     # decile 1 has the highest minimum score
        if p >= lo:
            return d
    return 10


def action_for(decile: int, u: UserFeatures) -> str:
    if decile <= 2:
        return "remarket"
    if u.add_to_carts_7 > 0:
        return "cart reminder"
    return "no action"


app = FastAPI(title="GA4 shop - purchase propensity API", version="1.0.0",
              description="Scores the probability that a user orders in the next 14 days.")


@app.get("/health")
def health() -> dict:
    _, meta, version, _ = load()
    return {"status": "ok", "model": meta["model"], "model_version": version}


@app.get("/model")
def model_card() -> dict:
    _, meta, version, _ = load()
    return {"model_version": version, **{k: meta[k] for k in
            ["model", "features", "horizon_days", "lookback_days", "scored_as_of", "test_metrics", "decile_min_score"]}}


@app.post("/score", response_model=ScoreResponse)
def score(req: ScoreRequest) -> ScoreResponse:
    if len(req.users) > MAX_BATCH:
        raise HTTPException(status_code=413, detail=f"at most {MAX_BATCH} users per request")
    model, meta, version, cuts = load()
    X = pd.DataFrame([u.model_dump() for u in req.users])[meta["features"]]
    probs = model.predict_proba(X)[:, 1]
    out = []
    for u, p in zip(req.users, probs):
        d = decile_of(float(p), cuts)
        out.append(UserScore(user_id=u.user_id, probability=round(float(p), 6), decile=d, action=action_for(d, u)))
    return ScoreResponse(model_version=version, scores=out)
