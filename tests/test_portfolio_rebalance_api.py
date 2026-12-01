from fastapi.testclient import TestClient
from app.main import app

client=TestClient(app)

def test_rebalance_api_returns_trade_deltas_and_disclaimer():
    response=client.post("/api/v1/portfolio/rebalance-plan",json={
        "assets":[{"name":"Alpha","quantity":5,"current_price":100},{"name":"Beta","quantity":5,"current_price":100}],
        "target_weights":{"Alpha":75,"Beta":25},
    })
    assert response.status_code==200
    body=response.json()
    assert body["status"]=="PLANNED"
    assert body["result"]["buy_notional_total"]==250
    assert body["result"]["sell_notional_total"]==250
    assert body["result"]["xai"]["method"] and body["disclaimer"]

def test_rebalance_api_rejects_target_sum_not_100():
    response=client.post("/api/v1/portfolio/rebalance-plan",json={
        "assets":[{"name":"Alpha","quantity":5,"current_price":100}],
        "target_weights":{"Alpha":90},
    })
    assert response.status_code==422
    assert "sum to 100" in response.json()["detail"]

def test_rebalance_api_forbids_extra_asset_fields():
    response=client.post("/api/v1/portfolio/rebalance-plan",json={
        "assets":[{"name":"Alpha","quantity":5,"current_price":100,"broker":"x"}],
        "target_weights":{"Alpha":100},
    })
    assert response.status_code==422
