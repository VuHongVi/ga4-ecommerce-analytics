import pytest
from fastapi.testclient import TestClient

from api.main import MAX_BATCH, app, decile_of

client = TestClient(app)

ACTIVE_CARTER = {"user_id": "u1", "sessions_28": 6, "sessions_7": 3, "active_days_28": 4, "engaged_sessions_28": 6,
                 "page_views_28": 60, "engagement_min_28": 25, "item_views_28": 30, "item_views_7": 12,
                 "add_to_carts_28": 5, "add_to_carts_7": 3, "checkout_sessions_28": 2, "searches_28": 1,
                 "orders_before": 1, "revenue_before": 80, "days_since_last_visit": 0,
                 "days_since_first_visit": 40, "days_since_last_order": 20, "device_category": "desktop",
                 "last_channel": "Organic Search"}
ONE_PAGE = {"user_id": "u2", "sessions_28": 1, "active_days_28": 1, "page_views_28": 1,
            "days_since_last_visit": 27, "days_since_first_visit": 27, "device_category": "mobile"}


def test_health_and_model_card():
    assert client.get("/health").json()["status"] == "ok"
    card = client.get("/model").json()
    assert card["horizon_days"] == 14 and len(card["features"]) > 10
    assert 0.5 < card["test_metrics"]["roc_auc"] <= 1


def test_engaged_carter_outranks_one_page_visitor():
    r = client.post("/score", json={"users": [ACTIVE_CARTER, ONE_PAGE]})
    assert r.status_code == 200
    a, b = r.json()["scores"]
    assert a["probability"] > b["probability"]
    assert a["decile"] < b["decile"]
    assert a["action"] == "remarket" and b["action"] == "no action"


def test_validation_rejects_bad_input():
    bad = dict(ONE_PAGE, page_views_28=-1)
    assert client.post("/score", json={"users": [bad]}).status_code == 422
    assert client.post("/score", json={"users": []}).status_code == 422
    assert client.post("/score", json={"users": [dict(ONE_PAGE, device_category="tv")]}).status_code == 422


def test_batch_limit():
    r = client.post("/score", json={"users": [ONE_PAGE] * (MAX_BATCH + 1)})
    assert r.status_code == 413


@pytest.mark.parametrize("p,expected", [(0.5, 1), (0.005, 2), (0.001, 3), (-1.0, 10)])
def test_decile_mapping(p, expected):
    cuts = [(1, 0.01), (2, 0.002), (3, 0.0)]
    assert decile_of(p, cuts) == expected
