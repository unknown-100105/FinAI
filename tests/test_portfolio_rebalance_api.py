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

def test_rebalance_api_cost_estimates_are_optional_and_returned():
    baseline=client.post("/api/v1/portfolio/rebalance-plan",json={
        "assets":[{"name":"Alpha","quantity":5,"current_price":100},{"name":"Beta","quantity":5,"current_price":100}],
        "target_weights":{"Alpha":75,"Beta":25}
    })
    assert baseline.status_code==200
    assert baseline.json()["result"]["estimated_cost_total"]==0
    response=client.post("/api/v1/portfolio/rebalance-plan",json={
        "assets":[{"name":"Alpha","quantity":5,"current_price":100},{"name":"Beta","quantity":5,"current_price":100}],
        "target_weights":{"Alpha":75,"Beta":25},
        "cost_assumptions":{"commission_bps":10,"slippage_bps":25,"sell_tax_bps":50}
    })
    assert response.status_code==200
    assert response.json()["result"]["estimated_cost_total"]==3.01
    assert response.json()["result"]["estimated_net_cash_outflow"]==3.01


def test_rebalance_api_rejects_invalid_cost_rates():
    response=client.post("/api/v1/portfolio/rebalance-plan",json={
        "assets":[{"name":"Alpha","quantity":5,"current_price":100}],
        "target_weights":{"Alpha":100},
        "cost_assumptions":{"commission_bps":1001}
    })
    assert response.status_code==422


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
