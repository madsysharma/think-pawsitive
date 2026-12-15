"""HTTP API (FastAPI TestClient; no server needed)."""

import importlib

import pytest
from fastapi.testclient import TestClient

from tests.test_fraud_and_money import _bot_events, _human_events


@pytest.fixture(scope="module")
def client(monkeypatch_module):
    monkeypatch_module.setenv("PAWSITIVE_ADMIN_TOKEN", "test-token")
    import pawsitive.api as api

    importlib.reload(api)
    return TestClient(api.app)


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_diagnose_fresh_listing(client, adult_dog):
    r = client.post("/api/listing/diagnose", json=adult_dog)
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["p_long_stay"] <= 1 and body["funding_goals"]


def test_fraud_score_endpoint(client):
    r = client.post("/api/fraud/score", json={"events": _bot_events() + _human_events()})
    rows = {d["user_id"]: d for d in r.json()["user_days"]}
    assert rows["bot"]["flagged"] and not rows["alice"]["flagged"]


def test_settlement_requires_admin(client):
    client.post("/api/events", json={"events": _bot_events() + _human_events()})
    assert client.post("/api/settle", params={"day": 5, "sponsor_pool_rm": 50}).status_code == 403
    r = client.post("/api/settle", params={"day": 5, "sponsor_pool_rm": 50},
                    headers={"X-Admin-Token": "test-token"})
    assert r.status_code == 200 and r.json()["flagged_users"] == 1
    assert client.get("/api/payouts").json()[0]["shelter_id"] == "s2"


def test_static_site_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "Pawsitive" in r.text
